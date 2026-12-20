"""Pure tests for the listing extraction helpers (no Claude call)."""

from unittest.mock import patch

from frappe.tests.utils import FrappeTestCase

from aqar.ai.claude import StructuredResult
from aqar.listings import extraction
from aqar.listings import fields as F

FULL = {
	"purpose": "rent",
	"property_type": "apartment",
	"governorate": "القاهرة",
	"city": "القاهرة الجديدة",
	"district": "التجمع الخامس",
	"compound": None,
	"area_sqm": 160,
	"bedrooms": 3,
	"bathrooms": 2,
	"floor": 2,
	"finishing": "super_lux",
	"furnished": False,
	"price_egp": 15000,
	"payment": "monthly",
	"deposit_egp": 15000,
	"amenities": ["elevator", "parking", "jacuzzi"],
	"advertiser_role": "owner",
	"title": "شقة 3 غرف للإيجار في التجمع الخامس",
	"description": "شقة سوبر لوكس.",
	"confidence": {f: 0.9 for f in F.CONFIDENCE_FIELDS},
}


class TestSchema(FrappeTestCase):
	def test_strict_object_with_every_field_required(self):
		s = extraction.schema()
		self.assertFalse(s["additionalProperties"])
		self.assertEqual(set(s["required"]), set(s["properties"]))
		for f in ("purpose", "price_egp", "amenities", "confidence", "title", "description"):
			self.assertIn(f, s["properties"])
		conf = s["properties"]["confidence"]
		self.assertFalse(conf["additionalProperties"])
		self.assertEqual(set(conf["required"]), set(F.CONFIDENCE_FIELDS))

	def test_enums_allow_null(self):
		purpose = extraction.schema()["properties"]["purpose"]
		self.assertIn({"type": "null"}, purpose["anyOf"])
		self.assertEqual(purpose["anyOf"][0]["enum"], ["rent", "sale"])


class TestNormalize(FrappeTestCase):
	def test_keeps_valid_values(self):
		d = extraction.normalize(FULL)
		self.assertEqual(d["bedrooms"], 3)
		self.assertEqual(d["price_egp"], 15000.0)
		self.assertEqual(d["district"], "التجمع الخامس")
		self.assertEqual(d["missing_fields"], [])
		self.assertEqual(d["confidence"]["price_egp"], 0.9)

	def test_drops_unknown_amenities_and_enums(self):
		d = extraction.normalize({**FULL, "finishing": "luxury", "property_type": "castle"})
		self.assertEqual(d["amenities"], ["elevator", "parking"])
		self.assertIsNone(d["finishing"])
		self.assertIsNone(d["property_type"])
		self.assertIn("property_type", d["missing_fields"])

	def test_rejects_out_of_range_and_wrong_types(self):
		d = extraction.normalize(
			{**FULL, "price_egp": 15, "bedrooms": "3", "area_sqm": True, "floor": 2.6, "furnished": "yes"}
		)
		self.assertIsNone(d["price_egp"])
		self.assertIsNone(d["bedrooms"])
		self.assertIsNone(d["area_sqm"])
		self.assertEqual(d["floor"], 3)
		self.assertIsNone(d["furnished"])
		self.assertEqual(d["confidence"]["price_egp"], 0.0)

	def test_ground_floor_and_basement_are_valid(self):
		self.assertEqual(extraction.normalize({**FULL, "floor": 0})["floor"], 0)
		self.assertEqual(extraction.normalize({**FULL, "floor": -1})["floor"], -1)

	def test_user_choice_overrides_model(self):
		d = extraction.normalize({**FULL, "purpose": "sale", "advertiser_role": "owner"}, "rent", "broker")
		self.assertEqual(d["purpose"], "rent")
		self.assertEqual(d["advertiser_role"], "broker")
		self.assertEqual(d["confidence"]["purpose"], 1.0)

	def test_rent_defaults_to_monthly_with_low_confidence(self):
		d = extraction.normalize({**FULL, "payment": None}, "rent")
		self.assertEqual(d["payment"], "monthly")
		self.assertIn("payment", extraction.low_confidence_fields(d))

	def test_garbage_input(self):
		d = extraction.normalize("not a dict", "sale")
		self.assertEqual(d["purpose"], "sale")
		self.assertIn("price_egp", d["missing_fields"])
		self.assertEqual(d["amenities"], [])
		self.assertEqual(d["title"], "")

	def test_confidence_clamped(self):
		d = extraction.normalize({**FULL, "confidence": {**FULL["confidence"], "bedrooms": 7, "city": -1}})
		self.assertEqual(d["confidence"]["bedrooms"], 1.0)
		self.assertEqual(d["confidence"]["city"], 0.0)


class TestFollowUps(FrappeTestCase):
	def test_at_most_two_in_priority_order(self):
		d = extraction.normalize({"purpose": "rent"}, "rent")
		qs = extraction.follow_up_questions(d)
		self.assertEqual([q["field"] for q in qs], ["price_egp", "district"])
		self.assertTrue(all(q["question"] for q in qs))

	def test_none_when_complete(self):
		self.assertEqual(extraction.follow_up_questions(extraction.normalize(FULL)), [])

	def test_asks_floor_when_only_floor_unknown(self):
		qs = extraction.follow_up_questions(extraction.normalize({**FULL, "floor": None}))
		self.assertEqual([q["field"] for q in qs], ["floor"])


class TestExtract(FrappeTestCase):
	def test_calls_claude_with_schema_and_normalises(self):
		result = StructuredResult(data=FULL, model="claude-opus-5-5", input_tokens=900, output_tokens=300)
		with patch("aqar.listings.extraction.claude.structured", return_value=result) as call:
			draft, usage = extraction.extract("شقة ٣ أوض في التجمع", "rent", "owner")
		system, user, schema = call.call_args.args
		self.assertIs(system, extraction.SYSTEM)
		self.assertIn("<ad>", user)
		self.assertIn("for rent", user)
		self.assertEqual(schema, extraction.schema())
		self.assertEqual(draft["bedrooms"], 3)
		self.assertEqual(usage["input_tokens"], 900)

	def test_previous_values_go_in_the_prompt(self):
		prompt = extraction.user_prompt("السعر 12 ألف", "rent", previous={"bedrooms": 3, "title": "x"})
		self.assertIn('"bedrooms": 3', prompt)
		self.assertNotIn("title", prompt)


class TestEvalScoring(FrappeTestCase):
	def test_fixture_is_valid(self):
		import json

		from aqar.listings import eval as ev

		with open(ev.FIXTURE, encoding="utf-8") as f:
			examples = json.load(f)["examples"]
		self.assertGreaterEqual(len(examples), 10)
		for ex in examples:
			self.assertIn(ex["purpose"], F.PURPOSES)
			for field in ex["expected"]:
				self.assertIn(field, F.CONFIDENCE_FIELDS, ex["id"])

	def test_per_field_accuracy(self):
		from aqar.listings.eval import score

		examples = [
			{"id": "a", "expected": {"price_egp": 15000, "district": "التجمع الخامس", "bedrooms": 3}},
			{"id": "b", "expected": {"price_egp": 9000, "furnished": True}},
			{"id": "c", "expected": {"price_egp": 1}},
		]
		drafts = {
			"a": {"price_egp": 15000.0, "district": "التجمع الخامس الجديد", "bedrooms": 2},
			"b": {"price_egp": 9000, "furnished": False},
		}
		report = score(examples, drafts)
		self.assertEqual(report["per_field"]["price_egp"], round(2 / 3, 3))
		self.assertEqual(report["per_field"]["district"], 1.0)
		self.assertEqual(report["per_field"]["bedrooms"], 0.0)
		self.assertEqual(report["overall"], round(3 / 6, 3))
		self.assertEqual(len(report["misses"]), 3)
