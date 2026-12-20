"""Unit tests for dedup scoring. Plain unittest, so they run under pytest and
under `bench run-tests` (FrappeTestCase is not needed: no database access)."""

import math
import unittest

from ..scoring import (
	ATTACH_TO_UNIT,
	BLOCK_SAME_ADVERTISER,
	MANUAL_REVIEW,
	NEW_UNIT,
	DedupConfig,
	ListingFeatures,
	UnitFeatures,
	cosine_similarity,
	decide,
	description_signal,
	distance_signal,
	find_generic_phashes,
	floor_area_signal,
	hamming_distance,
	haversine_m,
	identity_signal,
	image_signal,
	normalize_phone,
	phash_to_hex,
	phash_to_signed,
	phash_to_unsigned,
	score_candidate,
)

# A hash with the top bit set: larger than signed BIGINT max as unsigned.
HIGH = 0xF0F0_F0F0_F0F0_F0F0
LOW = 0x0F0F_0F0F_0F0F_0F0F
LAT, LNG = 30.0300, 31.4700  # New Cairo


def flip(h: int, bits: int) -> int:
	"""Flip the lowest `bits` bits of a 64-bit hash."""
	return h ^ ((1 << bits) - 1)


def metres_north(m: float) -> float:
	return LAT + m / 111_195.0


class TestPHash(unittest.TestCase):
	def test_signed_unsigned_round_trip(self):
		signed = phash_to_signed(HIGH)
		self.assertLess(signed, 0)
		self.assertGreaterEqual(signed, -(1 << 63))
		self.assertEqual(phash_to_unsigned(signed), HIGH)
		self.assertEqual(phash_to_signed(LOW), LOW)

	def test_extremes(self):
		self.assertEqual(phash_to_signed((1 << 64) - 1), -1)
		self.assertEqual(phash_to_unsigned(-1), (1 << 64) - 1)
		self.assertEqual(phash_to_signed(1 << 63), -(1 << 63))
		self.assertEqual(phash_to_unsigned(0), 0)

	def test_hex(self):
		self.assertEqual(phash_to_hex(HIGH), "f0f0f0f0f0f0f0f0")
		self.assertEqual(phash_to_unsigned("f0f0f0f0f0f0f0f0"), HIGH)
		self.assertEqual(phash_to_unsigned("0xF0F0F0F0F0F0F0F0"), HIGH)
		self.assertEqual(phash_to_hex(phash_to_signed(HIGH)), "f0f0f0f0f0f0f0f0")

	def test_out_of_range(self):
		with self.assertRaises(ValueError):
			phash_to_unsigned(1 << 64)
		with self.assertRaises(ValueError):
			phash_to_unsigned(-(1 << 63) - 1)
		with self.assertRaises(ValueError):
			phash_to_unsigned("1" * 17)
		with self.assertRaises(TypeError):
			phash_to_unsigned(1.5)
		with self.assertRaises(TypeError):
			phash_to_unsigned(True)

	def test_hamming_mixed_representations(self):
		near = flip(HIGH, 3)
		self.assertEqual(hamming_distance(HIGH, near), 3)
		self.assertEqual(hamming_distance(phash_to_signed(HIGH), near), 3)
		self.assertEqual(hamming_distance(phash_to_signed(HIGH), phash_to_signed(near)), 3)
		self.assertEqual(hamming_distance(phash_to_hex(HIGH), phash_to_signed(near)), 3)
		self.assertEqual(hamming_distance(HIGH, LOW), 64)
		self.assertEqual(hamming_distance(-1, 0), 64)

	def test_signed_xor_matches_sql_bit_count(self):
		# MariaDB BIT_COUNT(a ^ b) on signed BIGINTs works on the 64-bit pattern.
		a, b = phash_to_signed(HIGH), phash_to_signed(flip(HIGH, 5))
		self.assertEqual(((a ^ b) & ((1 << 64) - 1)).bit_count(), 5)


class TestImageSignal(unittest.TestCase):
	def test_all_match(self):
		s = image_signal([HIGH, LOW], [flip(HIGH, 6), flip(LOW, 1)])
		self.assertEqual(s["points"], 40)
		self.assertEqual(s["matched"], 2)

	def test_threshold_boundary(self):
		self.assertEqual(image_signal([HIGH], [flip(HIGH, 6)])["matched"], 1)
		self.assertEqual(image_signal([HIGH], [flip(HIGH, 7)])["matched"], 0)

	def test_partial_ratio(self):
		s = image_signal([HIGH, LOW, 0x1234, 0xABCDEF], [HIGH])
		self.assertEqual(s["points"], 10)

	def test_empty(self):
		self.assertEqual(image_signal([], [HIGH])["points"], 0)
		self.assertEqual(image_signal([HIGH], [])["points"], 0)

	def test_signed_storage_matches(self):
		s = image_signal([HIGH], [phash_to_signed(flip(HIGH, 2))])
		self.assertEqual(s["points"], 40)

	def test_generic_images_ignored(self):
		render = HIGH
		s = image_signal([render, LOW], [render], generic_phashes=[render])
		self.assertEqual(s["points"], 0)
		self.assertEqual(s["compared"], 1)
		self.assertEqual(s["generic_ignored"], 1)

	def test_only_generic_images(self):
		s = image_signal([HIGH], [HIGH], generic_phashes=[flip(HIGH, 1)])
		self.assertEqual(s["points"], 0)


class TestGeneric(unittest.TestCase):
	def test_more_than_five_units(self):
		images = [(f"U{i}", flip(HIGH, i % 3)) for i in range(6)] + [("U0", LOW)]
		generic = find_generic_phashes(images)
		self.assertIn(HIGH, generic)
		self.assertNotIn(LOW, generic)

	def test_five_units_not_generic(self):
		images = [(f"U{i}", HIGH) for i in range(5)]
		self.assertEqual(find_generic_phashes(images), set())

	def test_same_unit_counts_once(self):
		images = [("U1", HIGH)] * 10
		self.assertEqual(find_generic_phashes(images), set())


class TestDistance(unittest.TestCase):
	def test_haversine(self):
		self.assertAlmostEqual(haversine_m(LAT, LNG, metres_north(100), LNG), 100, delta=0.5)

	def test_curve(self):
		def pts(m):
			return distance_signal(
				ListingFeatures(lat=LAT, lng=LNG), UnitFeatures(lat=metres_north(m), lng=LNG)
			)["points"]

		self.assertEqual(pts(0), 20)
		self.assertEqual(pts(29), 20)
		self.assertAlmostEqual(pts(165), 10, delta=0.1)
		self.assertEqual(pts(300.5), 0)
		self.assertEqual(pts(5000), 0)

	def test_unknown_location(self):
		self.assertEqual(distance_signal(ListingFeatures(), UnitFeatures(lat=LAT, lng=LNG))["points"], 0)

	def test_zero_coordinates_are_valid(self):
		s = distance_signal(ListingFeatures(lat=0.0, lng=0.0), UnitFeatures(lat=0.0, lng=0.0))
		self.assertEqual(s["points"], 20)


class TestFloorArea(unittest.TestCase):
	def test_same_floor_same_area(self):
		s = floor_area_signal(ListingFeatures(floor=3, area_sqm=150), UnitFeatures(floor=3, area_sqm=155))
		self.assertEqual(s["points"], 15)

	def test_area_outside_tolerance(self):
		s = floor_area_signal(ListingFeatures(floor=3, area_sqm=150), UnitFeatures(floor=3, area_sqm=170))
		self.assertEqual(s["points"], 0)

	def test_unknown_floor_half(self):
		s = floor_area_signal(ListingFeatures(floor=None, area_sqm=150), UnitFeatures(floor=3, area_sqm=150))
		self.assertEqual(s["points"], 7.5)

	def test_ground_floor_zero_is_known(self):
		s = floor_area_signal(ListingFeatures(floor=0, area_sqm=150), UnitFeatures(floor=0, area_sqm=150))
		self.assertEqual(s["points"], 15)

	def test_different_floor_zero(self):
		s = floor_area_signal(ListingFeatures(floor=2, area_sqm=150), UnitFeatures(floor=5, area_sqm=150))
		self.assertEqual(s["points"], 0)
		self.assertEqual(s["floor"], "different")

	def test_missing_area(self):
		s = floor_area_signal(ListingFeatures(floor=3), UnitFeatures(floor=3, area_sqm=150))
		self.assertEqual(s["points"], 0)


class TestDescription(unittest.TestCase):
	def test_cosine(self):
		self.assertAlmostEqual(cosine_similarity([1, 0], [1, 0]), 1)
		self.assertAlmostEqual(cosine_similarity([1, 0], [0, 1]), 0)
		self.assertAlmostEqual(cosine_similarity([1, 1], [1, 0]), 1 / math.sqrt(2))
		self.assertEqual(cosine_similarity([0, 0], [1, 0]), 0)
		with self.assertRaises(ValueError):
			cosine_similarity([1], [1, 2])

	def test_best_of_unit_listings(self):
		s = description_signal(
			ListingFeatures(description_embedding=[1, 0]),
			UnitFeatures(description_embeddings=[[0, 1], [1, 0]]),
		)
		self.assertEqual(s["points"], 15)

	def test_negative_clamped(self):
		s = description_signal(
			ListingFeatures(description_embedding=[1, 0]),
			UnitFeatures(description_embeddings=[[-1, 0]]),
		)
		self.assertEqual(s["points"], 0)

	def test_missing(self):
		self.assertEqual(description_signal(ListingFeatures(), UnitFeatures())["points"], 0)


class TestIdentity(unittest.TestCase):
	def test_phone_normalization(self):
		self.assertEqual(normalize_phone("+20 100 123 4567"), "1001234567")
		self.assertEqual(normalize_phone("01001234567"), "1001234567")
		self.assertEqual(normalize_phone("00201001234567"), "1001234567")
		self.assertEqual(normalize_phone(None), "")

	def test_same_phone(self):
		s = identity_signal(
			ListingFeatures(advertiser_phone="01001234567"),
			UnitFeatures(advertiser_phones=["+201001234567"]),
		)
		self.assertEqual(s["points"], 10)
		self.assertTrue(s["same_advertiser"])

	def test_same_compound_building(self):
		s = identity_signal(
			ListingFeatures(compound="Mivida ", building_no="12"),
			UnitFeatures(compound="mivida", building_no="12"),
		)
		self.assertEqual(s["points"], 10)
		self.assertTrue(s["same_building"])

	def test_compound_only_not_enough(self):
		s = identity_signal(
			ListingFeatures(compound="Mivida"), UnitFeatures(compound="Mivida", building_no="12")
		)
		self.assertEqual(s["points"], 0)

	def test_empty_phone_never_matches(self):
		s = identity_signal(ListingFeatures(), UnitFeatures(advertiser_phones=[""]))
		self.assertEqual(s["points"], 0)


def full_match(**overrides):
	listing = {
		"phashes": [HIGH, LOW],
		"lat": LAT,
		"lng": LNG,
		"floor": 4,
		"area_sqm": 150,
		"description_embedding": [1, 0, 0],
		"advertiser_phone": "01001234567",
		"compound": "Mivida",
		"building_no": "12",
	}
	unit = {
		"phashes": [phash_to_signed(flip(HIGH, 2)), LOW],
		"lat": metres_north(10),
		"lng": LNG,
		"floor": 4,
		"area_sqm": 152,
		"description_embeddings": [[1, 0, 0]],
		"advertiser_phones": ["01119998888"],
		"compound": "Mivida",
		"building_no": "12",
	}
	listing.update(overrides.pop("listing", {}))
	unit.update(overrides.pop("unit", {}))
	return ListingFeatures(**listing), UnitFeatures(**unit)


class TestScore(unittest.TestCase):
	def test_decide_thresholds(self):
		self.assertEqual(decide(100), ATTACH_TO_UNIT)
		self.assertEqual(decide(75), ATTACH_TO_UNIT)
		self.assertEqual(decide(74.99), MANUAL_REVIEW)
		self.assertEqual(decide(45), MANUAL_REVIEW)
		self.assertEqual(decide(44.99), NEW_UNIT)
		self.assertEqual(decide(0), NEW_UNIT)

	def test_full_match_attaches(self):
		r = score_candidate(*full_match())
		self.assertEqual(r.score, 100)
		self.assertEqual(r.decision, ATTACH_TO_UNIT)
		self.assertEqual(set(r.signals), {"images", "distance", "floor_area", "description", "identity"})

	def test_nothing_in_common(self):
		r = score_candidate(ListingFeatures(phashes=[HIGH]), UnitFeatures(phashes=[LOW]))
		self.assertEqual(r.score, 0)
		self.assertEqual(r.decision, NEW_UNIT)

	def test_score_in_range(self):
		r = score_candidate(*full_match())
		self.assertGreaterEqual(r.score, 0)
		self.assertLessEqual(r.score, 100)

	def test_broker_changed_address_photos_still_flag(self):
		# Same photos and description, but location 5 km away and no building info.
		listing, unit = full_match(
			unit={"lat": metres_north(5000), "compound": None, "building_no": None, "floor": None}
		)
		r = score_candidate(listing, unit)
		# 40 images + 15 description + 7.5 unknown floor = 62.5
		self.assertEqual(r.score, 62.5)
		self.assertEqual(r.decision, MANUAL_REVIEW)

	def test_same_advertiser_twice_is_blocked(self):
		r = score_candidate(*full_match(unit={"advertiser_phones": ["+20 100 123 4567"]}))
		self.assertEqual(r.decision, BLOCK_SAME_ADVERTISER)

	def test_same_advertiser_low_score_not_blocked(self):
		# Same broker, different apartment far away: not a duplicate.
		listing = ListingFeatures(phashes=[HIGH], advertiser_phone="01001234567")
		unit = UnitFeatures(phashes=[LOW], advertiser_phones=["01001234567"])
		r = score_candidate(listing, unit)
		self.assertEqual(r.decision, NEW_UNIT)

	def test_twin_units_different_floors_go_to_review(self):
		# Same model in the same building, developer-like photos still match.
		r = score_candidate(*full_match(unit={"floor": 7}))
		self.assertEqual(r.signals["floor_area"]["points"], 0)
		self.assertEqual(r.score, 85)
		self.assertEqual(r.decision, MANUAL_REVIEW)

	def test_generic_renders_dont_inflate_score(self):
		listing, unit = full_match(
			listing={"phashes": [HIGH]},
			unit={"phashes": [HIGH], "lat": metres_north(5000), "description_embeddings": []},
		)
		without = score_candidate(listing, unit)
		with_generic = score_candidate(listing, unit, generic_phashes=[HIGH])
		self.assertEqual(without.signals["images"]["points"], 40)
		self.assertEqual(with_generic.signals["images"]["points"], 0)
		self.assertEqual(with_generic.decision, NEW_UNIT)

	def test_custom_weights_are_rescaled_to_100(self):
		cfg = DedupConfig(weight_images=80)  # sums to 140
		r = score_candidate(*full_match(), config=cfg)
		self.assertEqual(r.score, 100)
		listing, unit = full_match(listing={"phashes": []})
		r = score_candidate(listing, unit, config=cfg)
		self.assertAlmostEqual(r.score, 60 * 100 / 140, places=2)

	def test_custom_thresholds(self):
		cfg = DedupConfig(auto_attach_threshold=90, review_threshold=60)
		r = score_candidate(*full_match(unit={"floor": 7}), config=cfg)
		self.assertEqual(r.decision, MANUAL_REVIEW)
		r = score_candidate(*full_match(listing={"phashes": [0x1]}), config=cfg)
		self.assertEqual(r.decision, MANUAL_REVIEW)  # 60

	def test_signals_are_json_safe(self):
		import json

		r = score_candidate(*full_match())
		json.dumps(r.signals)


if __name__ == "__main__":
	unittest.main()
