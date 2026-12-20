"""Duplicate detection end to end: pHash job, candidate search, publish decisions,
ops review queue. Scoring maths itself is covered in aqar/dedup/tests."""

from unittest.mock import patch

import frappe

from aqar.api import dedup as ops_api
from aqar.api import listing as api
from aqar.dedup import engine, phash, units
from aqar.dedup import jobs as dedup_jobs
from aqar.dedup.tests.test_phash import photo
from aqar.tests.test_api_listing import ListingAPITestCase, TestPublish
from aqar.tests.utils import make_app_user

THIRD = "+201221234567"
FOURTH = "+201111234567"
# ~5.5 km north of the default pin: outside the geohash blocking window.
FAR_LAT = 30.0631


class DedupTestCase(ListingAPITestCase):
	payload = TestPublish.payload

	def setUp(self):
		super().setUp()
		self.third = make_app_user(THIRD, role="broker")
		self.fourth = make_app_user(FOURTH, role="owner")
		self.seed = 1000

	def photo_file(self, seed: int, **kw) -> str:
		return self.private_file(f"p{seed}.jpg", content=photo(seed, size=(400, 300), fmt="JPEG", **kw))

	def photos(self, seeds, **kw) -> list[str]:
		return [self.photo_file(s, **kw) for s in seeds]

	def as_user(self, app_user):
		frappe.set_user(app_user.user)

	def post(self, app_user, seeds, embedding=None, **kw):
		"""Publish a listing as `app_user` with photos made from `seeds`."""
		self.as_user(app_user)
		name = self.draft()
		out = self.publish(name, self.payload(images=self.photos(seeds), **kw), embedding)
		return out

	def check(self, app_user, seeds, embedding=None, **kw):
		"""Run check_duplicates + job only. Returns (draft name, data, dedup_status())."""
		self.as_user(app_user)
		name = self.draft()
		data = self.payload(images=self.photos(seeds), **kw)
		api.check_duplicates(name, data)
		self.run_dedup(name, embedding)
		return name, data, api.dedup_status(name)

	def seed_unit(self, phashes, lat, advertiser, floor=2, area=160, bedrooms=3):
		"""A unit with one active listing whose photos have the given pHashes (no files)."""
		unit = frappe.get_doc(
			{
				"doctype": "Property Unit",
				"lat": lat,
				"lng": 31.4914,
				"floor": floor,
				"area_sqm": area,
				"bedrooms": bedrooms,
				"district": "التجمع الخامس",
			}
		).insert(ignore_permissions=True)
		listing = frappe.get_doc(
			{
				"doctype": "Listing",
				"advertiser": advertiser,
				"purpose": "rent",
				"price_egp": 10000,
				"status": "active",
				"unit": unit.name,
				"images": [{"file_url": f"/files/seed{i}.jpg", "sort_order": i} for i in range(len(phashes))],
			}
		)
		listing.flags.ignore_listing_limit = True
		listing.insert(ignore_permissions=True)
		for row, h in zip(listing.images, phashes):
			frappe.db.sql(
				"update `tabListing Image` set phash = %s where name = %s", (phash.to_signed(h), row.name)
			)
		return unit.name


class TestPHashJob(DedupTestCase):
	def test_hashes_stored_signed_with_hex_and_size(self):
		name, _data, status = self.check(self.me, [1, 2, 3])
		self.assertEqual(status["status"], "done")
		rows = frappe.db.sql(
			"select phash, phash_hex, width, height from `tabListing Image` where parent = %s",
			name,
			as_dict=True,
		)
		self.assertEqual(len(rows), 3)
		for r in rows:
			self.assertEqual(phash.to_hex(r.phash), r.phash_hex)
			self.assertEqual((r.width, r.height), (400, 300))
			self.assertTrue(phash.INT64_MIN <= r.phash <= phash.INT64_MAX)

	def test_sql_bit_count_matches_python_on_high_bit_hashes(self):
		high = 0xF0F0_F0F0_F0F0_F0F0
		unit = self.seed_unit([high ^ 0b111], lat=30.0131, advertiser=self.other.name)
		self.assertIn(unit, engine.units_with_similar_image(phash.to_signed(high), 3))
		self.assertNotIn(unit, engine.units_with_similar_image(phash.to_signed(high), 2))

	def test_recheck_reuses_existing_hashes(self):
		name, data, _ = self.check(self.me, [1, 2, 3])
		with patch("aqar.dedup.jobs.storage.read_bytes") as read_bytes:
			api.check_duplicates(name, data)
			self.run_dedup(name)
		read_bytes.assert_not_called()
		self.assertEqual(api.dedup_status(name)["status"], "done")

	def test_unreadable_image_fails_softly(self):
		self.as_user(self.me)
		name = self.draft()
		images = self.photos([1, 2]) + [self.private_file("bad.png", content=b"not really an image")]
		api.check_duplicates(name, self.payload(images=images))
		self.run_dedup(name)
		status = api.dedup_status(name)
		self.assertEqual(status["status"], "failed")
		self.assertEqual(status["error"], dedup_jobs.BAD_IMAGE_MESSAGE)

	def test_stale_job_is_ignored(self):
		name, _data, _ = self.check(self.me, [1, 2, 3])
		with patch("aqar.dedup.jobs.engine.evaluate") as evaluate:
			dedup_jobs.check_listing(name, "not-the-current-hash")
		evaluate.assert_not_called()

	def test_embedding_error_still_scores(self):
		self.as_user(self.me)
		name = self.draft()
		api.check_duplicates(name, self.payload(images=self.photos([1, 2, 3])))
		with (
			patch("aqar.dedup.jobs.frappe.publish_realtime"),
			patch("aqar.dedup.jobs.frappe.db.commit"),
			patch("aqar.dedup.jobs.embeddings.embed", side_effect=RuntimeError("down")),
			patch("aqar.dedup.jobs.frappe.log_error") as log_error,
		):
			dedup_jobs.check_listing(name, frappe.db.get_value("Listing", name, "dedup_checked_hash"))
		log_error.assert_called_once()
		self.assertEqual(api.dedup_status(name)["status"], "done")

	def test_check_enqueues_job_and_validates(self):
		self.as_user(self.me)
		name = self.draft()
		self.enqueue.reset_mock()
		out = api.check_duplicates(name, self.payload(images=self.photos([1, 2, 3])))
		self.assertEqual(out["status"], "queued")
		self.assertEqual(self.enqueue.call_args.args[0], "aqar.dedup.jobs.check_listing")
		self.assertTrue(self.enqueue.call_args.kwargs["enqueue_after_commit"])
		with self.assertRaises(frappe.ValidationError):
			api.check_duplicates(name, self.payload(images=[]))
		self.as_user(self.other)
		with self.assertRaises(frappe.DoesNotExistError):
			api.check_duplicates(name, self.payload())


class TestDecisions(DedupTestCase):
	def test_first_listing_gets_new_unit(self):
		out = self.post(self.me, [1, 2, 3])
		self.assertEqual(out["decision"], "new_unit")
		self.assertEqual(out["status"], "active")
		self.assertEqual(
			frappe.db.get_value("Property Unit", out["unit"], "canonical_listing"), out["listing"]
		)

	def test_same_photos_same_place_attaches(self):
		first = self.post(self.other, [1, 2, 3], advertiser_role="broker")
		# Same apartment, re-compressed photos, posted by the owner.
		name, data, status = self.check(self.me, [1, 2, 3], quality=50)
		self.assertEqual(status["decision"], "attach_to_unit")
		self.assertEqual(status["unit"]["name"], first["unit"])
		self.assertEqual(status["unit"]["listings"], 1)
		self.assertTrue(status["unit"]["cover"])
		self.assertNotIn("advertiser", status["unit"])

		out = api.publish(name, data)
		self.assertEqual(out["decision"], "attach_to_unit")
		self.assertEqual(out["unit"], first["unit"])
		self.assertEqual(out["status"], "active")
		self.assertEqual(frappe.db.count("Property Unit", {"name": ["in", [first["unit"], out["unit"]]]}), 1)
		# PRD: canonical listing is the owner's, then the oldest.
		self.assertEqual(frappe.db.get_value("Property Unit", first["unit"], "canonical_listing"), name)

	def test_owner_choice_after_check_does_not_need_recheck(self):
		self.post(self.other, [1, 2, 3])
		name, data, status = self.check(self.me, [1, 2, 3])
		self.assertEqual(status["decision"], "attach_to_unit")
		data.update(advertiser_role="broker", price_egp=17000)
		self.assertEqual(api.publish(name, data)["decision"], "attach_to_unit")

	def test_medium_score_goes_to_review(self):
		vec = [0.1, 0.9, 0.3]
		first = self.post(self.other, [1, 2, 3], embedding=vec)
		# Different photos, same pin/floor/area and the same description: 20 + 15 + 15 = 50.
		name, data, status = self.check(self.me, [4, 5, 6], embedding=vec)
		self.assertEqual(status["decision"], "manual_review")
		out = api.publish(name, data)
		self.assertEqual(out["status"], "review")
		self.assertNotEqual(out["unit"], first["unit"])
		self.assertIsNone(out["expires_on"])
		cand = frappe.get_all(
			"Dedup Candidate", filters={"listing": name}, fields=["candidate_unit", "decision", "score"]
		)
		self.assertEqual(len(cand), 1)
		self.assertEqual(cand[0].candidate_unit, first["unit"])
		self.assertEqual(cand[0].decision, "pending")
		self.assertAlmostEqual(cand[0].score, 50, places=0)

	def test_low_score_new_unit(self):
		first = self.post(self.other, [1, 2, 3])
		out = self.post(self.me, [4, 5, 6], floor=7)
		self.assertEqual(out["decision"], "new_unit")
		self.assertNotEqual(out["unit"], first["unit"])

	def test_same_advertiser_twice_is_blocked(self):
		first = self.post(self.me, [1, 2, 3])
		name, data, status = self.check(self.me, [1, 2, 3])
		self.assertEqual(status["decision"], "block_same_advertiser")
		self.assertEqual(status["own_listing"], first["listing"])
		with self.assertRaises(api.DuplicateOfOwnListing):
			api.publish(name, data)
		self.assertEqual(frappe.db.get_value("Listing", name, "status"), "draft")

	def test_twin_units_on_other_floors_go_to_review(self):
		# Same developer photos, same building, different floor: never auto-attach.
		self.post(self.other, [1, 2, 3])
		_name, _data, status = self.check(self.me, [1, 2, 3], floor=5)
		self.assertEqual(status["decision"], "manual_review")

	def test_photo_match_found_far_away(self):
		# Brokers sometimes change the address: same photos 5 km away still match.
		first = self.post(self.other, [1, 2, 3])
		name, _data, status = self.check(self.me, [1, 2, 3], lat=FAR_LAT)
		self.assertEqual(status["decision"], "manual_review")  # 40 photos + 15 floor/area
		result = frappe.parse_json(frappe.db.get_value("Listing", name, "dedup_result"))
		self.assertEqual(result["candidates"][0]["unit"], first["unit"])
		self.assertEqual(result["candidates"][0]["signals"]["distance"]["points"], 0)

	def test_blocking_needs_same_bedrooms_and_close_area(self):
		near_other_rooms = self.seed_unit([1], lat=30.0132, advertiser=self.other.name, bedrooms=2)
		near_bigger = self.seed_unit([2], lat=30.0132, advertiser=self.other.name, area=200)
		near_same = self.seed_unit([3], lat=30.0132, advertiser=self.other.name, area=170)
		far_same = self.seed_unit([4], lat=FAR_LAT, advertiser=self.other.name)
		found = engine.blocking_candidates(30.0131, 31.4914, 3, 160)
		self.assertIn(near_same, found)
		self.assertNotIn(near_other_rooms, found)
		self.assertNotIn(near_bigger, found)
		self.assertNotIn(far_same, found)

	def test_generic_render_is_ignored(self):
		render = phash.compute(photo(77, size=(400, 300), fmt="JPEG"))[0]
		seeded = [
			self.seed_unit([render], lat=30.0131 + 0.05 * (i + 1), advertiser=self.other.name)
			for i in range(6)
		]
		name, _data, status = self.check(self.me, [77, 8, 9])
		self.assertEqual(status["decision"], "new_unit")
		flags = frappe.get_all(
			"Listing Image", filters={"parent": name}, fields=["is_generic"], order_by="sort_order asc"
		)
		self.assertEqual([f.is_generic for f in flags], [1, 0, 0])
		result = frappe.parse_json(frappe.db.get_value("Listing", name, "dedup_result"))
		self.assertFalse({c["unit"] for c in result["candidates"]} & set(seeded))

	def test_five_units_is_not_generic_yet(self):
		render = phash.compute(photo(77, size=(400, 300), fmt="JPEG"))[0]
		for i in range(5):
			self.seed_unit([render], lat=30.0131 + 0.05 * (i + 1), advertiser=self.other.name)
		name, _data, _status = self.check(self.me, [77, 8, 9])
		self.assertEqual(
			frappe.db.get_value("Listing Image", {"parent": name, "sort_order": 0}, "is_generic"), 0
		)

	def test_weights_and_thresholds_from_app_settings(self):
		self.post(self.other, [1, 2, 3])
		frappe.set_user("Administrator")
		# Runs before the savepoint rollback, so the next read reloads the old values.
		self.addCleanup(frappe.clear_document_cache, "App Settings", "App Settings")
		settings = frappe.get_single("App Settings")
		settings.dedup_auto_attach_min = 90
		settings.dedup_manual_review_min = 50
		settings.save()
		_name, _data, status = self.check(self.me, [1, 2, 3])
		self.assertEqual(status["decision"], "manual_review")  # 75 < 90


class TestPublishGuards(DedupTestCase):
	def test_publish_needs_a_finished_check(self):
		self.as_user(self.me)
		name = self.draft()
		data = self.payload(images=self.photos([1, 2, 3]))
		with self.assertRaises(api.DedupCheckRequired):
			api.publish(name, data)
		api.check_duplicates(name, data)
		with self.assertRaises(api.DedupCheckRequired):  # job not run yet
			api.publish(name, data)

	def test_changed_photos_or_place_need_a_new_check(self):
		name, data, _ = self.check(self.me, [1, 2, 3])
		for change in ({"lat": 30.02}, {"images": self.photos([4, 5, 6])}, {"floor": 9}):
			with self.subTest(change=change), self.assertRaises(api.DedupCheckRequired):
				api.publish(name, {**data, **change})
		api.publish(name, {**data, "price_egp": 20000, "cover_index": 2})
		doc = frappe.get_doc("Listing", name)
		self.assertEqual(doc.price_egp, 20000)
		self.assertEqual([i.is_cover for i in doc.images], [0, 0, 1])
		# Photo rows (and their pHash) survive publishing.
		self.assertEqual(frappe.db.count("Listing Image", {"parent": name, "phash": ["is", "set"]}), 3)

	def test_attach_target_closed_meanwhile_makes_new_unit(self):
		first = self.post(self.other, [1, 2, 3])
		name, data, status = self.check(self.me, [1, 2, 3])
		self.assertEqual(status["decision"], "attach_to_unit")
		frappe.db.set_value("Property Unit", first["unit"], "status", "rented")
		out = api.publish(name, data)
		self.assertEqual(out["decision"], "new_unit")
		self.assertNotEqual(out["unit"], first["unit"])

	def test_review_counts_toward_free_limit(self):
		vec = [1.0, 0.0]
		self.post(self.other, [1, 2, 3], embedding=vec)
		for i in range(2):
			self.post(self.me, [10 + 3 * i, 11 + 3 * i, 12 + 3 * i], lat=30.1 + i / 10)
		name, data, status = self.check(self.me, [4, 5, 6], embedding=vec)
		self.assertEqual(status["decision"], "manual_review")
		self.assertEqual(api.publish(name, data)["status"], "review")
		with self.assertRaises(frappe.ValidationError):
			self.post(self.me, [30, 31, 32], lat=30.4)


class TestOpsReview(DedupTestCase):
	def review_listing(self):
		vec = [0.2, 0.4, 0.9]
		first = self.post(self.other, [1, 2, 3], embedding=vec)
		out = self.post(self.me, [4, 5, 6], embedding=vec)
		self.assertEqual(out["status"], "review")
		cand = frappe.db.get_value("Dedup Candidate", {"listing": out["listing"]})
		frappe.set_user("Administrator")
		return first, out, cand

	def test_queue_shows_both_sides(self):
		first, out, cand = self.review_listing()
		rows = ops_api.queue()
		row = next(r for r in rows if r["name"] == cand)
		self.assertEqual(row["listing"]["name"], out["listing"])
		self.assertEqual(len(row["new_unit"]["photos"]), 3)
		self.assertEqual(row["candidate_unit"]["name"], first["unit"])
		self.assertEqual(len(row["candidate_unit"]["photos"]), 3)
		self.assertIn("images", row["signals"])

	def test_merge(self):
		first, out, cand = self.review_listing()
		res = ops_api.resolve(cand, "merge")
		self.assertEqual(res["decision"], "merged")
		listing = frappe.get_doc("Listing", out["listing"])
		self.assertEqual(listing.unit, first["unit"])
		self.assertEqual(listing.status, "active")
		self.assertEqual(listing.dedup_decision, "attach_to_unit")
		self.assertTrue(listing.expires_on)
		self.assertFalse(frappe.db.exists("Property Unit", out["unit"]))
		self.assertEqual(frappe.db.get_value("Dedup Candidate", cand, "reviewed_by"), "Administrator")
		# The owner's listing becomes canonical (the first one was posted by an owner too, and is older).
		self.assertEqual(
			frappe.db.get_value("Property Unit", first["unit"], "canonical_listing"), first["listing"]
		)

	def test_keep_separate(self):
		_first, out, cand = self.review_listing()
		ops_api.resolve(cand, "keep_separate")
		listing = frappe.get_doc("Listing", out["listing"])
		self.assertEqual(listing.status, "active")
		self.assertEqual(listing.unit, out["unit"])
		self.assertEqual(listing.dedup_decision, "new_unit")
		self.assertEqual(
			frappe.db.get_value("Property Unit", out["unit"], "canonical_listing"), out["listing"]
		)
		with self.assertRaises(frappe.ValidationError):
			ops_api.resolve(cand, "merge")  # already decided

	def test_only_ops(self):
		_first, _out, cand = self.review_listing()
		self.as_user(self.me)
		with self.assertRaises(frappe.PermissionError):
			ops_api.queue()
		with self.assertRaises(frappe.PermissionError):
			ops_api.resolve(cand, "merge")
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.ValidationError):
			ops_api.resolve(cand, "delete")

	def test_merge_closes_other_candidates(self):
		vec = [0.3, 0.3, 0.3]
		a = self.post(self.other, [1, 2, 3], embedding=vec)
		b = self.seed_unit([], lat=30.01312, advertiser=self.third.name)
		frappe.db.set_value("Listing", {"unit": b}, "description_embedding", frappe.as_json(vec))
		out = self.post(self.me, [4, 5, 6], embedding=vec)
		cands = frappe.get_all("Dedup Candidate", filters={"listing": out["listing"]}, pluck="name")
		self.assertEqual(len(cands), 2)
		frappe.set_user("Administrator")
		merge = frappe.db.get_value(
			"Dedup Candidate", {"listing": out["listing"], "candidate_unit": a["unit"]}
		)
		ops_api.resolve(merge, "merge")
		other = next(c for c in cands if c != merge)
		self.assertEqual(frappe.db.get_value("Dedup Candidate", other, "decision"), "new")


class TestUnits(DedupTestCase):
	def test_canonical_owner_first_then_oldest(self):
		broker = self.post(self.third, [1, 2, 3], advertiser_role="broker")
		unit = broker["unit"]
		self.assertEqual(frappe.db.get_value("Property Unit", unit, "canonical_listing"), broker["listing"])
		owner = self.post(self.fourth, [1, 2, 3], quality=60)
		self.assertEqual(owner["unit"], unit)
		self.assertEqual(frappe.db.get_value("Property Unit", unit, "canonical_listing"), owner["listing"])
		# Owner's listing expires: back to the broker.
		frappe.set_user("Administrator")
		frappe.db.set_value("Listing", owner["listing"], "status", "expired")
		doc = frappe.get_doc("Listing", owner["listing"])
		doc.status = "active"
		doc.save(ignore_permissions=True)
		doc.status = "expired"
		doc.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value("Property Unit", unit, "canonical_listing"), broker["listing"])

	def test_close_unit_expires_every_listing(self):
		a = self.post(self.third, [1, 2, 3], advertiser_role="broker")
		b = self.post(self.fourth, [1, 2, 3], quality=60)
		frappe.set_user("Administrator")
		expired = units.close_unit(a["unit"], "rented")
		self.assertEqual(set(expired), {a["listing"], b["listing"]})
		self.assertEqual(frappe.db.get_value("Property Unit", a["unit"], "status"), "rented")
		self.assertIsNone(frappe.db.get_value("Property Unit", a["unit"], "canonical_listing"))
		with self.assertRaises(frappe.ValidationError):
			units.close_unit(a["unit"], "gone")
