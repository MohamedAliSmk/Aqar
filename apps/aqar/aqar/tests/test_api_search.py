from unittest.mock import patch

import frappe

from aqar.ai.claude import StructuredResult
from aqar.api import search as api
from aqar.search import documents, meili, query_parse
from aqar.search import params as P
from aqar.tests.search_fixtures import NEW_CAIRO, REHAB, ZAYED, SearchTestCase


def names(res) -> list[str]:
	return [r["name"] for r in res["results"]]


class TestSearchUnits(SearchTestCase):
	def setUp(self):
		super().setUp()
		self.cheap = self.unit(bedrooms=2, area_sqm=110, finishing="semi")
		self.live(self.cheap, price=9000)
		self.mid = self.unit(REHAB, district="الرحاب", bedrooms=3, area_sqm=150, finishing="full")
		self.live(self.mid, price=15000, furnished=1)
		self.sale = self.unit(ZAYED, district="الشيخ زايد", city="الجيزة", bedrooms=3, area_sqm=180)
		self.live(self.sale, purpose="sale", price=3_000_000)

	def test_returns_units_once_with_card_fields(self):
		# A second advertiser on the same apartment doesn't add a second result.
		self.live(self.mid, role="broker", price=14000)
		res = api.units()
		self.assertEqual(res["total"], 3)
		self.assertEqual(sorted(names(res)), sorted([self.cheap.name, self.mid.name, self.sale.name]))
		card = next(r for r in res["results"] if r["name"] == self.mid.name)
		self.assertEqual(card["listings_count"], 2)
		self.assertEqual(card["rent_price"], 14000)
		self.assertTrue(card["has_owner"])
		self.assertTrue(card["furnished"])
		self.assertEqual((card["lat"], card["lng"]), REHAB)
		self.assertTrue(card["cover"].endswith("-0.jpg"))
		self.assertNotIn("_geo", card)

	def test_filters(self):
		cases = [
			({"purpose": "rent"}, {self.cheap.name, self.mid.name}),
			({"purpose": "sale"}, {self.sale.name}),
			({"purpose": "rent", "price_max": 10000}, {self.cheap.name}),
			({"purpose": "rent", "price_min": 10000}, {self.mid.name}),
			({"bedrooms_min": 3}, {self.mid.name, self.sale.name}),
			({"area_min": 140, "area_max": 160}, {self.mid.name}),
			({"districts": "الرحاب,الشيخ زايد"}, {self.mid.name, self.sale.name}),
			({"districts": '["الرحاب"]'}, {self.mid.name}),
			({"city": "الجيزة"}, {self.sale.name}),
			({"finishing": "semi,full"}, {self.cheap.name, self.mid.name}),
			({"furnished": "1"}, {self.mid.name}),
			({"q": "الرحاب"}, {self.mid.name}),
			({"bbox": "29.9,31.3,30.1,31.6"}, {self.cheap.name, self.mid.name}),
			({"bbox": "30.03,31.3,30.1,31.6"}, {self.mid.name}),
		]
		for kw, expected in cases:
			with self.subTest(kw=kw):
				self.assertEqual(set(names(api.units(**kw))), expected)

	def test_hides_closed_units_and_non_active_listings(self):
		rented = self.unit()
		self.live(rented)
		frappe.db.set_value("Property Unit", rented.name, "status", "rented")
		in_review = self.unit()
		self.live(in_review, status="review")
		draft_only = self.unit()
		self.live(draft_only, status="draft")
		self.assertNotIn(rented.name, names(api.units()))
		self.assertNotIn(in_review.name, names(api.units()))
		self.assertNotIn(draft_only.name, names(api.units()))

	def test_sort_newest_cheapest_nearest(self):
		self.assertEqual(names(api.units()), [self.sale.name, self.mid.name, self.cheap.name])
		self.assertEqual(names(api.units(purpose="rent", sort="cheapest")), [self.cheap.name, self.mid.name])
		self.assertEqual(
			# Rehab sits a little further north, so it's nearer to Zayed's latitude.
			names(api.units(sort="nearest", lat=ZAYED[0], lng=ZAYED[1])),
			[self.sale.name, self.mid.name, self.cheap.name],
		)
		self.assertEqual(names(api.units(sort="nearest", lat=REHAB[0], lng=REHAB[1]))[0], self.mid.name)

	def test_owner_before_broker_on_equal_price(self):
		by_broker = self.unit()
		self.live(by_broker, role="broker", price=12000)
		by_owner = self.unit()
		self.live(by_owner, role="owner", price=12000)
		by_broker2 = self.unit()
		self.live(by_broker2, role="broker", price=12000)
		order = names(api.units(purpose="rent", sort="cheapest", price_min=12000, price_max=12000))
		self.assertEqual(order[0], by_owner.name)

	def test_pagination(self):
		res = api.units(page_size=2)
		self.assertEqual((res["total"], res["pages"], len(res["results"])), (3, 2, 2))
		res2 = api.units(page_size=2, page=2)
		self.assertEqual(len(res2["results"]), 1)
		self.assertFalse(set(names(res)) & set(names(res2)))

	def test_invalid_input_is_a_validation_error(self):
		with self.assertRaises(frappe.ValidationError):
			api.units(purpose="lease")
		with self.assertRaises(frappe.ValidationError):
			api.units(sort="nearest")

	def test_guest_can_search(self):
		frappe.set_user("Guest")
		self.assertEqual(api.units()["total"], 3)

	def test_meilisearch_used_when_configured_and_sql_when_it_fails(self):
		doc = documents.unit_document(self.mid.name)
		with (
			patch.object(meili, "configured", return_value=True),
			patch.object(meili, "search", return_value={"hits": [doc], "total": 1}) as search,
		):
			res = api.units(purpose="rent")
		self.assertEqual(names(res), [self.mid.name])
		self.assertEqual(search.call_args.args[0].purpose, "rent")

		with (
			patch.object(meili, "configured", return_value=True),
			patch.object(meili, "search", side_effect=meili.MeiliError("down")),
			patch("aqar.api.search.frappe.log_error") as log_error,
		):
			res = api.units(purpose="rent")
		self.assertEqual(res["total"], 2)
		log_error.assert_called_once()


class TestSearchDocument(SearchTestCase):
	def test_folds_listings_into_the_unit(self):
		unit = self.unit(amenities='["elevator"]')
		broker = self.live(unit, role="broker", price=16000, title="إعلان السمسار")
		self.live(unit, role="owner", price=15000, title="إعلان المالك")
		self.live(unit, role="broker", purpose="sale", price=2_000_000)
		doc = documents.unit_document(unit.name)
		self.assertEqual(doc["id"], unit.name)
		self.assertEqual(doc["purposes"], ["rent", "sale"])
		self.assertEqual((doc["rent_price"], doc["sale_price"], doc["price_min"]), (15000, 2_000_000, 15000))
		self.assertEqual(doc["title"], "إعلان المالك")  # owner first
		self.assertTrue(doc["has_owner"])
		self.assertEqual(doc["listings_count"], 3)
		self.assertEqual(doc["amenities"], ["elevator"])
		self.assertEqual(doc["_geo"], {"lat": NEW_CAIRO[0], "lng": NEW_CAIRO[1]})
		self.assertIn(unit.name, doc["cover"])
		self.assertNotIn(broker.advertiser, doc["cover"].split("-")[1])

	def test_not_searchable(self):
		unit = self.unit()
		self.assertIsNone(documents.unit_document(unit.name))  # no listings
		self.live(unit, status="review")
		self.assertIsNone(documents.unit_document(unit.name))
		self.assertIsNone(documents.unit_document("no-such-unit"))


class TestSearchSync(SearchTestCase):
	def sync_calls(self):
		return [
			c.kwargs["unit"] for c in self.enqueue.call_args_list if c.args[0] == "aqar.search.sync.sync_unit"
		]

	def test_nothing_queued_without_meilisearch(self):
		unit = self.unit()
		self.live(unit)
		self.assertEqual(self.sync_calls(), [])

	def test_listing_and_unit_changes_queue_a_sync_once_per_request(self):
		with patch.object(meili, "configured", return_value=True):
			unit = self.unit()
			listing = self.live(unit)
			listing.reload()
			listing.price_egp = 14000
			listing.save(ignore_permissions=True)
		self.assertEqual(self.sync_calls(), [unit.name])
		self.assertTrue(all(c.kwargs.get("enqueue_after_commit") for c in self.enqueue.call_args_list))

	def test_draft_changes_dont_queue(self):
		unit = self.unit()
		with patch.object(meili, "configured", return_value=True):
			frappe.local.flags.pop("aqar_search_sync", None)
			self.enqueue.reset_mock()
			self.live(unit, status="draft")
		self.assertEqual(self.sync_calls(), [])

	def test_sync_job_upserts_or_deletes(self):
		unit = self.unit()
		self.live(unit)
		from aqar.search import sync

		with (
			patch.object(meili, "ensure_index"),
			patch.object(meili, "upsert") as upsert,
			patch.object(meili, "delete") as delete,
		):
			sync.sync_unit(unit.name)
			upsert.assert_called_once()
			self.assertEqual(upsert.call_args.args[0][0]["id"], unit.name)
			frappe.db.set_value("Property Unit", unit.name, "status", "rented")
			sync.sync_unit(unit.name)
			delete.assert_called_once_with([unit.name])


class TestParseQuery(SearchTestCase):
	def setUp(self):
		super().setUp()
		self.me = self.user("seeker")
		key = "aqar:search_parse:" + self.me.name
		frappe.cache.delete(frappe.cache.make_key(key))
		self.addCleanup(frappe.cache.delete, frappe.cache.make_key(key))

	def test_text_queues_a_job_and_status_reads_the_cache(self):
		frappe.set_user(self.me.user)
		out = api.parse_query(text="عايز شقة 3 أوض في التجمع تحت 15 ألف")
		self.assertEqual(out["status"], "queued")
		job = self.enqueue.call_args
		self.assertEqual(job.args[0], "aqar.search.query_parse.parse_job")
		self.assertEqual(job.kwargs["token"], out["token"])
		self.assertEqual(api.parse_status(out["token"])["status"], "queued")

		answer = {
			"purpose": "rent",
			"property_type": None,
			"districts": ["التجمع الخامس"],
			"city": None,
			"price_min": None,
			"price_max": 15000,
			"area_min": None,
			"area_max": None,
			"bedrooms_min": 3,
			"bedrooms_max": 3,
			"finishing": [],
			"furnished": None,
			"summary": "شقة 3 أوض للإيجار في التجمع الخامس تحت 15 ألف",
		}
		with (
			patch("aqar.ai.claude.structured", return_value=StructuredResult(answer, "m", 10, 5)) as claude,
			patch("aqar.search.query_parse.frappe.publish_realtime") as realtime,
		):
			query_parse.parse_job(
				**{k: v for k, v in job.kwargs.items() if k in ("token", "text", "audio_url", "user")}
			)
		self.assertIn("التجمع", claude.call_args.args[1])
		state = api.parse_status(out["token"])
		self.assertEqual(state["status"], "done")
		self.assertEqual(state["filters"]["price_max"], 15000)
		self.assertEqual(state["filters"]["districts"], ["التجمع الخامس"])
		self.assertTrue(realtime.called)
		# The filters go straight into search.units.
		P.clean(state["filters"])

	def test_failure_is_reported_not_raised(self):
		with (
			patch("aqar.ai.claude.structured", side_effect=RuntimeError("boom")),
			patch("aqar.search.query_parse.frappe.log_error"),
		):
			query_parse.parse_job("tok123", text="شقة")
		self.assertEqual(query_parse.get_state("tok123")["status"], "failed")

	def test_guest_text_ok_voice_needs_login(self):
		frappe.set_user("Guest")
		frappe.local.request_ip = "203.0.113.9"
		frappe.cache.delete(frappe.cache.make_key("aqar:search_parse:ip:203.0.113.9"))
		self.assertEqual(api.parse_query(text="شقة في الرحاب")["status"], "queued")
		with self.assertRaises(frappe.PermissionError):
			api.parse_query(audio_url="/private/files/x.webm")

	def test_validation_and_rate_limit(self):
		frappe.set_user(self.me.user)
		with self.assertRaises(frappe.ValidationError):
			api.parse_query(text="   ")
		with self.assertRaises(frappe.ValidationError):
			api.parse_query(text="x" * 501)
		with self.assertRaises(frappe.ValidationError):
			api.parse_query(audio_url="/private/files/not-mine.webm")
		for _ in range(30):
			api.parse_query(text="شقة")
		with self.assertRaises(frappe.TooManyRequestsError):
			api.parse_query(text="شقة")

	def test_unknown_token(self):
		with self.assertRaises(frappe.DoesNotExistError):
			api.parse_status("nope")


def _meili_up() -> bool:
	if not frappe.conf.get("meilisearch_url"):
		return False
	try:
		meili._request("GET", "/health", timeout=1)
		return True
	except meili.MeiliError:
		return False


class TestMeilisearchLive(SearchTestCase):
	"""Runs only when the site has meilisearch_url set and Meilisearch answers."""

	def setUp(self):
		super().setUp()
		self.meili_configured.return_value = True
		if not _meili_up():
			self.skipTest("Meilisearch not configured or not running")
		uid = f"aqar_test_{frappe.generate_hash(length=8)}"
		patch.object(meili, "index_uid", return_value=uid).start()
		self.addCleanup(lambda: meili._request("DELETE", f"/indexes/{uid}", timeout=5))

	def test_same_results_as_sql(self):
		from aqar.search import sync

		cheap = self.unit(bedrooms=2, area_sqm=110, finishing="semi")
		self.live(cheap, price=9000)
		mid = self.unit(REHAB, district="الرحاب", bedrooms=3, area_sqm=150, finishing="full")
		self.live(mid, price=15000, furnished=1)
		self.live(mid, role="broker", price=14000)
		sale = self.unit(ZAYED, district="الشيخ زايد", city="الجيزة", bedrooms=3, area_sqm=180)
		self.live(sale, purpose="sale", price=3_000_000)
		self.assertEqual(sync.reindex_all(), 3)

		cases = [
			{},
			{"purpose": "rent", "sort": "cheapest"},
			{"purpose": "rent", "price_max": 10000},
			{"bedrooms_min": 3, "sort": "nearest", "lat": ZAYED[0], "lng": ZAYED[1]},
			{"districts": ["الرحاب", "الشيخ زايد"]},
			{"q": "الرحاب"},
			{"q": "الشيخ زايد"},
			{"furnished": True},
			{"bbox": [29.9, 31.3, 30.1, 31.6]},
			{"page_size": 2, "page": 2},
		]
		for kw in cases:
			with self.subTest(kw=kw):
				p = P.clean(kw)
				from_meili = meili.search(p)
				from_db = api.db.search(p)
				self.assertEqual([h["id"] for h in from_meili["hits"]], [h["id"] for h in from_db["hits"]])
				self.assertEqual(from_meili["total"], from_db["total"])

		# A unit that closes leaves the index on the next sync.
		frappe.db.set_value("Property Unit", mid.name, "status", "rented")
		meili.wait_for(sync.sync_unit(mid.name))
		self.assertEqual({h["id"] for h in meili.search(P.clean({}))["hits"]}, {cheap.name, sale.name})
