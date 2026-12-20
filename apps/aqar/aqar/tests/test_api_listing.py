import zlib
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from aqar.ai.claude import StructuredResult
from aqar.api import listing as api
from aqar.dedup import jobs as dedup_jobs
from aqar.dedup.tests.test_phash import photo
from aqar.listings import jobs
from aqar.tests.test_extraction import FULL
from aqar.tests.utils import make_app_user

PHONE = "+201001234567"
OTHER = "+201551234567"


def parse_events(realtime) -> list[str]:
	return [c.args[1]["status"] for c in realtime.call_args_list if c.args[0] == jobs.REALTIME_EVENT]


class ListingAPITestCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("aqar_listing_test")
		self.addCleanup(frappe.db.rollback, save_point="aqar_listing_test")
		self.addCleanup(frappe.set_user, "Administrator")
		self.me = make_app_user(PHONE, role="owner", full_name="Owner")
		self.other = make_app_user(OTHER, role="broker")
		self.enqueue = patch("aqar.api.listing.frappe.enqueue").start()
		self.addCleanup(patch.stopall)
		for app_user in (self.me, self.other):
			key = frappe.cache.make_key(f"aqar:parse:{app_user.name}")
			frappe.cache.delete(key)
			self.addCleanup(frappe.cache.delete, key)
		frappe.set_user(self.me.user)

	def private_file(self, name="a.png", content=None):
		if content is None:
			# A distinct "photo" per file: Frappe reuses one file_url for identical
			# content, and dedup must not see unrelated test photos as the same.
			self._n = getattr(self, "_n", 0) + 1
			content = photo(zlib.crc32(f"{self.id()}:{self._n}".encode()), size=(64, 48))
		return (
			frappe.get_doc({"doctype": "File", "file_name": name, "content": content, "is_private": 1})
			.insert(ignore_permissions=True)
			.file_url
		)

	def run_dedup(self, name, embedding=None):
		"""Run the dedup job inline, as the worker would after check_duplicates."""
		with (
			patch("aqar.dedup.jobs.frappe.publish_realtime"),
			patch("aqar.dedup.jobs.frappe.db.commit"),
			patch("aqar.dedup.jobs.frappe.db.rollback"),
			patch("aqar.dedup.jobs.embeddings.embed", return_value=embedding),
		):
			dedup_jobs.check_listing(name, frappe.db.get_value("Listing", name, "dedup_checked_hash"))

	def publish(self, name, data, embedding=None):
		"""check_duplicates -> job -> publish, the way the app does it."""
		api.check_duplicates(name, data)
		self.run_dedup(name, embedding)
		return api.publish(name, data)

	def draft(self, **kw):
		result = api.parse(purpose="rent", text="شقة ٣ أوض في التجمع الخامس ١٥ ألف", **kw)
		return result["listing"]

	def run_job(self, name, data=FULL, transcript="شقة للإيجار", **job_kw):
		result = StructuredResult(data=data, model="claude-opus-5-5", input_tokens=900, output_tokens=300)
		with (
			patch("aqar.listings.extraction.claude.structured", return_value=result) as claude_call,
			patch("aqar.listings.jobs.stt.transcribe", return_value=transcript) as stt_call,
			patch("aqar.listings.jobs.frappe.publish_realtime") as realtime,
			patch("aqar.listings.jobs.frappe.db.commit"),
		):
			jobs.parse_listing(name, **job_kw)
		return claude_call, stt_call, realtime


class TestUploadMedia(ListingAPITestCase):
	def test_frappe_mode_when_r2_not_configured(self):
		with patch("aqar.api.listing.storage.r2_configured", return_value=False):
			self.assertEqual(api.upload_media("image", "image/jpeg", 200_000), {"mode": "frappe"})

	def test_r2_mode_signs_under_user_prefix(self):
		with (
			patch("aqar.api.listing.storage.r2_configured", return_value=True),
			patch("aqar.media.storage._s3") as s3,
			patch("aqar.media.storage._settings") as settings,
		):
			settings.return_value.r2_bucket = "aqar-media"
			settings.return_value.r2_public_base_url = "https://media.example.com/"
			s3.return_value.generate_presigned_url.return_value = "https://signed"
			out = api.upload_media("audio", "audio/webm;codecs=opus", 300_000)
		self.assertEqual(out["mode"], "r2")
		self.assertEqual(out["upload_url"], "https://signed")
		self.assertTrue(
			out["file_url"].startswith(f"https://media.example.com/listings/{self.me.name}/audio/")
		)
		self.assertTrue(out["file_url"].endswith(".webm"))
		params = s3.return_value.generate_presigned_url.call_args.kwargs["Params"]
		self.assertEqual(params["ContentType"], "audio/webm")

	def test_rejects_bad_kind_type_and_size(self):
		for args in (
			("video", "video/mp4", 100),
			("image", "image/gif", 100),
			("audio", "image/jpeg", 100),
			("image", "image/jpeg", 0),
			("image", "image/jpeg", 6 * 1024 * 1024),
		):
			with self.subTest(args=args), self.assertRaises(frappe.ValidationError):
				api.upload_media(*args)

	def test_requires_login(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			api.upload_media("image", "image/jpeg", 100)


class TestParse(ListingAPITestCase):
	def test_creates_draft_and_enqueues_job(self):
		out = api.parse(purpose="rent", text="  شقة للإيجار  ")
		doc = frappe.get_doc("Listing", out["listing"])
		self.assertEqual(doc.status, "draft")
		self.assertEqual(doc.advertiser, self.me.name)
		self.assertEqual(doc.advertiser_role, "owner")
		self.assertEqual(doc.raw_text, "شقة للإيجار")
		self.assertEqual(doc.parse_status, "queued")
		self.enqueue.assert_called_once()
		self.assertEqual(self.enqueue.call_args.args[0], "aqar.listings.jobs.parse_listing")
		kw = self.enqueue.call_args.kwargs
		self.assertEqual(kw["listing"], doc.name)
		self.assertEqual(kw["job_id"], out["job_id"])
		self.assertTrue(kw["enqueue_after_commit"])

	def test_broker_role_from_profile(self):
		frappe.set_user(self.other.user)
		out = api.parse(purpose="sale", text="شقة للبيع")
		self.assertEqual(frappe.db.get_value("Listing", out["listing"], "advertiser_role"), "broker")

	def test_validation(self):
		with self.assertRaises(frappe.ValidationError):
			api.parse(purpose="rent")  # no text, no audio
		with self.assertRaises(frappe.ValidationError):
			api.parse(purpose="lease", text="x")
		with self.assertRaises(frappe.ValidationError):
			api.parse(purpose="rent", text="x" * (api.MAX_TEXT + 1))
		self.enqueue.assert_not_called()

	def test_audio_must_belong_to_user(self):
		frappe.set_user(self.other.user)
		url = self.private_file("v.webm", b"OggS")
		frappe.set_user(self.me.user)
		with self.assertRaises(frappe.ValidationError):
			api.parse(purpose="rent", audio_url=url)
		with self.assertRaises(frappe.ValidationError):
			api.parse(purpose="rent", audio_url="https://evil.example.com/v.webm")

	def test_own_audio_accepted(self):
		url = self.private_file("v.webm", b"OggS")
		out = api.parse(purpose="rent", audio_url=url)
		self.assertEqual(self.enqueue.call_args.kwargs["audio_url"], url)
		self.assertEqual(frappe.db.get_value("Listing", out["listing"], "audio_file"), url)

	def test_twenty_per_hour(self):
		for _ in range(20):
			api.parse(purpose="rent", text="x")
		with self.assertRaises(api.ParseRateLimited):
			api.parse(purpose="rent", text="x")

	def test_add_more_to_own_draft_only(self):
		name = self.draft()
		frappe.db.set_value("Listing", name, "parse_status", "done")
		api.parse(listing=name, text="والسعر ١٢ ألف")
		self.assertIn("والسعر", frappe.db.get_value("Listing", name, "raw_text"))
		frappe.db.set_value("Listing", name, "parse_status", "done")
		frappe.set_user(self.other.user)
		with self.assertRaises(frappe.DoesNotExistError):
			api.parse(listing=name, text="x")

	def test_cannot_reparse_while_running(self):
		name = self.draft()
		with self.assertRaises(frappe.ValidationError):
			api.parse(listing=name, text="x")


class TestParseJob(ListingAPITestCase):
	def test_text_only(self):
		name = self.draft()
		claude_call, stt_call, realtime = self.run_job(name, append_text="شقة ٣ أوض")
		stt_call.assert_not_called()
		self.assertIn("شقة ٣ أوض", claude_call.call_args.args[1])
		doc = frappe.get_doc("Listing", name)
		self.assertEqual(doc.parse_status, "done")
		self.assertEqual(doc.price_egp, 15000)
		self.assertEqual(doc.payment, "monthly")
		self.assertTrue(doc.title)
		ai = frappe.parse_json(doc.ai_json)
		self.assertEqual(ai["bedrooms"], 3)
		self.assertEqual(ai["_usage"]["output_tokens"], 300)
		statuses = parse_events(realtime)
		self.assertEqual(statuses, ["extracting", "done"])
		self.assertEqual(realtime.call_args.kwargs["user"], self.me.user)

	def test_voice_is_transcribed_first(self):
		url = self.private_file("v.webm", b"OggS")
		name = api.parse(purpose="rent", audio_url=url)["listing"]
		claude_call, stt_call, realtime = self.run_job(name, audio_url=url, transcript="شقة في الرحاب")
		self.assertEqual(stt_call.call_args.args[0], b"OggS")
		self.assertIn("شقة في الرحاب", claude_call.call_args.args[1])
		self.assertEqual(frappe.db.get_value("Listing", name, "transcript"), "شقة في الرحاب")
		statuses = parse_events(realtime)
		self.assertEqual(statuses, ["transcribing", "extracting", "done"])

	def test_empty_transcript_fails_softly(self):
		url = self.private_file("v.webm", b"OggS")
		name = api.parse(purpose="rent", audio_url=url)["listing"]
		claude_call, _stt, _rt = self.run_job(name, audio_url=url, transcript="")
		claude_call.assert_not_called()
		doc = frappe.get_doc("Listing", name)
		self.assertEqual(doc.parse_status, "failed")
		self.assertEqual(doc.parse_error, jobs.EMPTY_MESSAGE)

	def test_provider_error_marks_failed(self):
		name = self.draft()
		with (
			patch("aqar.listings.extraction.claude.structured", side_effect=RuntimeError("boom")),
			patch("aqar.listings.jobs.frappe.publish_realtime"),
			patch("aqar.listings.jobs.frappe.db.commit"),
			patch("aqar.listings.jobs.frappe.db.rollback"),
			patch("aqar.listings.jobs.frappe.log_error") as log_error,
		):
			jobs.parse_listing(name, append_text="x")
		log_error.assert_called_once()
		self.assertEqual(frappe.db.get_value("Listing", name, "parse_status"), "failed")

	def test_parse_status_returns_draft_and_questions(self):
		name = self.draft()
		self.assertEqual(api.parse_status(name)["status"], "queued")
		self.run_job(name, data={**FULL, "price_egp": None, "floor": None}, append_text="x")
		out = api.parse_status(name)
		self.assertEqual(out["status"], "done")
		self.assertNotIn("_usage", out["draft"])
		self.assertEqual(out["draft"]["missing_fields"], ["price_egp"])
		self.assertEqual([q["field"] for q in out["questions"]], ["price_egp", "floor"])
		frappe.set_user(self.other.user)
		with self.assertRaises(frappe.DoesNotExistError):
			api.parse_status(name)


class TestPublish(ListingAPITestCase):
	def payload(self, **kw):
		data = {k: v for k, v in FULL.items() if k not in ("confidence",)}
		data["amenities"] = ["elevator", "parking"]
		data.update(
			{
				"lat": 30.0131,
				"lng": 31.4914,
				"images": [self.private_file(f"{i}.png") for i in range(3)],
				"cover_index": 1,
			}
		)
		data.update(kw)
		return data

	def test_publishes_with_new_unit(self):
		name = self.draft()
		out = self.publish(name, self.payload())
		doc = frappe.get_doc("Listing", name)
		self.assertEqual(doc.status, "active")
		self.assertEqual(doc.unit, out["unit"])
		self.assertTrue(doc.expires_on)
		self.assertEqual(len(doc.images), 3)
		self.assertEqual([i.is_cover for i in doc.images], [0, 1, 0])
		unit = frappe.get_doc("Property Unit", out["unit"])
		self.assertEqual(unit.bedrooms, 3)
		self.assertEqual(unit.district, "التجمع الخامس")
		self.assertTrue(unit.geohash7)
		self.assertEqual(unit.canonical_listing, name)
		self.assertEqual(frappe.parse_json(unit.amenities), ["elevator", "parking"])
		self.assertEqual(frappe.db.get_value("App User", self.me.name, "active_listings_count"), 1)

	def test_json_string_payload(self):
		name = self.draft()
		self.publish(name, frappe.as_json(self.payload()))
		self.assertEqual(frappe.db.get_value("Listing", name, "status"), "active")

	def test_missing_required_field(self):
		name = self.draft()
		with self.assertRaises(frappe.ValidationError):
			api.publish(name, self.payload(price_egp=None))

	def test_bad_values(self):
		name = self.draft()
		for kw in (
			{"bedrooms": 99},
			{"price_egp": "abc"},
			{"finishing": "gold"},
			{"amenities": ["helipad"]},
			{"lat": 48.85, "lng": 2.35},
			{"lat": None},
			{"images": []},
		):
			with self.subTest(kw=kw), self.assertRaises(frappe.ValidationError):
				api.publish(name, self.payload(**kw))
		self.assertEqual(frappe.db.get_value("Listing", name, "status"), "draft")

	def test_images_must_be_own_uploads(self):
		name = self.draft()
		frappe.set_user(self.other.user)
		theirs = self.private_file("x.png")
		frappe.set_user(self.me.user)
		data = self.payload()
		data["images"][0] = theirs
		with self.assertRaises(frappe.ValidationError):
			api.publish(name, data)

	def test_auto_title_when_empty(self):
		name = self.draft()
		self.publish(name, self.payload(title="  "))
		self.assertEqual(frappe.db.get_value("Listing", name, "title"), "شقة 3 غرف للإيجار في التجمع الخامس")

	def test_not_twice_and_not_others(self):
		name = self.draft()
		data = self.payload()
		self.publish(name, data)
		with self.assertRaises(frappe.ValidationError):
			api.publish(name, data)
		other_draft = self.draft()
		frappe.set_user(self.other.user)
		with self.assertRaises(frappe.DoesNotExistError):
			api.publish(other_draft, self.payload())

	def test_free_listing_limit(self):
		# 1 km apart, so dedup sees four different apartments.
		for i in range(3):
			self.assertEqual(self.publish(self.draft(), self.payload(lat=30.0 + i / 100))["status"], "active")
		with self.assertRaises(frappe.ValidationError):
			self.publish(self.draft(), self.payload(lat=30.05))


class TestMine(ListingAPITestCase):
	def test_lists_only_own_listings_with_cover(self):
		published = self.draft()
		data = TestPublish.payload(self)
		self.publish(published, data)
		self.draft()
		frappe.set_user(self.other.user)
		api.parse(purpose="sale", text="x")
		frappe.set_user(self.me.user)
		rows = api.mine()
		self.assertEqual(len(rows), 2)
		active = next(r for r in rows if r["name"] == published)
		self.assertEqual(active["cover"], data["images"][1])
		self.assertEqual(active["district"], "التجمع الخامس")
