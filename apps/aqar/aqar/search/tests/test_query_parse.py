import unittest

from aqar.search import params as P
from aqar.search import query_parse


class TestNormalize(unittest.TestCase):
	def test_keeps_valid_filters(self):
		out = query_parse.normalize(
			{
				"purpose": "rent",
				"property_type": "apartment",
				"districts": ["التجمع   الخامس", "التجمع الخامس", "", 5],
				"city": None,
				"price_min": None,
				"price_max": 15000,
				"area_min": None,
				"area_max": None,
				"bedrooms_min": 3,
				"bedrooms_max": 3,
				"finishing": ["super_lux", "gold"],
				"furnished": None,
				"summary": "شقة 3 أوض للإيجار في التجمع تحت 15 ألف",
			}
		)
		self.assertEqual(
			out,
			{
				"purpose": "rent",
				"property_type": "apartment",
				"districts": ["التجمع الخامس"],
				"price_max": 15000.0,
				"bedrooms_min": 3,
				"bedrooms_max": 3,
				"finishing": ["super_lux"],
				"summary": "شقة 3 أوض للإيجار في التجمع تحت 15 ألف",
			},
		)
		# What the model gives back must always be accepted by search.units.
		P.clean(out)

	def test_drops_nonsense(self):
		out = query_parse.normalize(
			{
				"purpose": "lease",
				"price_max": -5,
				"bedrooms_min": True,
				"area_min": "150",
				"furnished": "yes",
				"districts": "التجمع",
			}
		)
		self.assertEqual(out, {})
		self.assertEqual(query_parse.normalize("not a dict"), {})

	def test_swaps_reversed_ranges(self):
		out = query_parse.normalize({"price_min": 20000, "price_max": 10000})
		self.assertEqual((out["price_min"], out["price_max"]), (10000, 20000))

	def test_schema_requires_every_field(self):
		s = query_parse.schema()
		self.assertEqual(set(s["required"]), set(s["properties"]))
		self.assertFalse(s["additionalProperties"])
