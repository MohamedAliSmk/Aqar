from frappe.tests.utils import FrappeTestCase

from aqar.utils import geohash
from aqar.utils.phone import InvalidPhone, normalize_phone


class TestNormalizePhone(FrappeTestCase):
	def test_accepted_formats(self):
		for raw in (
			"01001234567",
			"+201001234567",
			"00201001234567",
			"201001234567",
			"1001234567",
			"010 0123 4567",
			"010-0123-4567",
			"٠١٠٠١٢٣٤٥٦٧",
			"۰۱۰۰۱۲۳۴۵۶۷",
		):
			with self.subTest(raw=raw):
				self.assertEqual(normalize_phone(raw), "+201001234567")

	def test_all_mobile_prefixes(self):
		for prefix in ("010", "011", "012", "015"):
			self.assertEqual(normalize_phone(prefix + "12345678"), "+2" + prefix + "12345678")

	def test_rejected(self):
		for raw in (
			"",
			"0100123456",
			"010012345678",
			"01312345678",
			"0223456789",
			"+971501234567",
			"abc",
			None,
			123,
		):
			with self.subTest(raw=raw), self.assertRaises(InvalidPhone):
				normalize_phone(raw)


class TestGeohash(FrappeTestCase):
	def test_known_values(self):
		# Reference values from the original geohash.org algorithm.
		self.assertEqual(geohash.encode(57.64911, 10.40744, 11), "u4pruydqqvj")
		self.assertEqual(geohash.encode(42.6, -5.6, 5), "ezs42")

	def test_precision_7_default(self):
		self.assertEqual(len(geohash.encode(30.0131, 31.4914)), 7)

	def test_nearby_points_share_prefix(self):
		a = geohash.encode(30.01310, 31.49140)
		b = geohash.encode(30.01312, 31.49142)
		self.assertEqual(a, b)

	def test_out_of_range(self):
		with self.assertRaises(ValueError):
			geohash.encode(91, 0)
		with self.assertRaises(ValueError):
			geohash.encode(0, -181)

	def test_bbox_contains_point(self):
		lat_lo, lat_hi, lng_lo, lng_hi = geohash.bbox(geohash.encode(30.0131, 31.4914))
		self.assertTrue(lat_lo <= 30.0131 <= lat_hi and lng_lo <= 31.4914 <= lng_hi)
		with self.assertRaises(ValueError):
			geohash.bbox("abc!")

	def test_neighbours(self):
		# Reference: the 8 neighbours of "ezs42" from the geohash.org algorithm.
		self.assertEqual(
			set(geohash.neighbours("ezs42")),
			{"ezs42", "ezs48", "ezs49", "ezs43", "ezs41", "ezs40", "ezefp", "ezefr", "ezefx"},
		)
		cell = geohash.encode(30.0131, 31.4914)
		around = geohash.neighbours(cell)
		self.assertEqual(len(around), 9)
		# A point ~150 m east lands in one of the 9 cells.
		self.assertIn(geohash.encode(30.0131, 31.4914 + 0.0015), around)
