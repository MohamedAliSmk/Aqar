import unittest

from aqar.search import meili
from aqar.search import params as P


class TestClean(unittest.TestCase):
	def test_defaults(self):
		p = P.clean({})
		self.assertEqual((p.sort, p.page, p.page_size, p.q), ("newest", 1, P.DEFAULT_PAGE_SIZE, ""))
		self.assertEqual(p.price_field, "price_min")

	def test_query_string_values(self):
		p = P.clean(
			{
				"q": "  التجمع   الخامس ",
				"purpose": "rent",
				"districts": "التجمع الخامس, الرحاب,",
				"price_max": "١٥٠٠٠",
				"bedrooms_min": "3",
				"finishing": "full,super_lux",
				"furnished": "0",
				"bbox": "29.9,31.3,30.1,31.6",
				"page": "2",
				"page_size": "10",
			}
		)
		self.assertEqual(p.q, "التجمع الخامس")
		self.assertEqual(p.districts, ["التجمع الخامس", "الرحاب"])
		self.assertEqual(p.price_max, 15000)
		self.assertEqual(p.bedrooms_min, 3)
		self.assertEqual(p.finishing, ["full", "super_lux"])
		self.assertIs(p.furnished, False)
		self.assertEqual(p.bbox, (29.9, 31.3, 30.1, 31.6))
		self.assertEqual((p.page, p.offset), (2, 10))
		self.assertEqual(p.price_field, "rent_price")

	def test_rejects_bad_input(self):
		bad = [
			{"purpose": "lease"},
			{"property_type": "castle"},
			{"price_min": "abc"},
			{"price_min": 20000, "price_max": 10000},
			{"bedrooms_min": 50},
			{"finishing": ["gold"]},
			{"furnished": "maybe"},
			{"bbox": "1,2,3"},
			{"bbox": "30.1,31.3,29.9,31.6"},  # south > north
			{"sort": "random"},
			{"page_size": 500},
			{"page": 0},
			{"lat": 48.8, "lng": 2.35},  # Paris
			{"sort": "nearest"},  # no point and no map
			{"districts": [f"d{i}" for i in range(P.MAX_DISTRICTS + 1)]},
			{"price_min": True},
		]
		for data in bad:
			with self.subTest(data=data), self.assertRaises(P.InvalidSearch):
				P.clean(data)

	def test_nearest_defaults_to_bbox_centre(self):
		p = P.clean({"sort": "nearest", "bbox": [30.0, 31.4, 30.2, 31.6]})
		self.assertAlmostEqual(p.near[0], 30.1)
		self.assertAlmostEqual(p.near[1], 31.5)
		p = P.clean({"sort": "nearest", "bbox": [30.0, 31.4, 30.2, 31.6], "lat": 30.05, "lng": 31.45})
		self.assertEqual(p.near, (30.05, 31.45))


class TestMeiliTranslation(unittest.TestCase):
	def test_quote_escapes(self):
		self.assertEqual(meili.quote('a"b\\c'), '"a\\"b\\\\c"')

	def test_filter(self):
		p = P.clean(
			{
				"purpose": "sale",
				"districts": ["الشيخ زايد", 'x"y'],
				"city": "الجيزة",
				"property_type": "apartment",
				"price_min": 1000000,
				"price_max": 2500000.5,
				"area_min": 100,
				"bedrooms_min": 2,
				"bedrooms_max": 3,
				"finishing": ["full"],
				"furnished": True,
				"bbox": "29.9,31.3,30.1,31.6",
			}
		)
		self.assertEqual(
			meili.build_filter(p),
			[
				'purposes = "sale"',
				'district IN ["الشيخ زايد", "x\\"y"]',
				'city = "الجيزة"',
				'property_type = "apartment"',
				"sale_price >= 1000000",
				"sale_price <= 2500000.5",
				"area_sqm >= 100",
				"bedrooms >= 2",
				"bedrooms <= 3",
				'finishing IN ["full"]',
				"furnished = true",
				"_geoBoundingBox([30.1, 31.6], [29.9, 31.3])",
			],
		)
		self.assertEqual(meili.build_filter(P.clean({})), [])

	def test_sort_puts_owner_first_on_ties(self):
		self.assertEqual(meili.build_sort(P.clean({})), ["published_at:desc", "has_owner:desc"])
		self.assertEqual(
			meili.build_sort(P.clean({"sort": "cheapest", "purpose": "rent"})),
			["rent_price:asc", "has_owner:desc", "published_at:desc"],
		)
		self.assertEqual(
			meili.build_sort(P.clean({"sort": "nearest", "lat": 30, "lng": 31.5})),
			["_geoPoint(30, 31.5):asc", "has_owner:desc", "published_at:desc"],
		)
