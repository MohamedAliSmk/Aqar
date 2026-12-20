"""pHash conversion and computation. Plain unittest: no database needed."""

import io
import random
import unittest

from PIL import Image

from aqar.dedup import phash

HIGH = 0xF0F0_F0F0_F0F0_F0F0
LOW = 0x0F0F_0F0F_0F0F_0F0F


def flip(h: int, bits: int) -> int:
	return h ^ ((1 << bits) - 1)


def photo(seed: int, size=(320, 240), fmt="PNG", **save_kw) -> bytes:
	"""A blocky random 'photo': distinct seeds give unrelated pHashes."""
	rnd = random.Random(seed)
	small = Image.new("RGB", (8, 6))
	small.putdata([tuple(rnd.randrange(256) for _ in range(3)) for _ in range(48)])
	img = small.resize(size, Image.BILINEAR)
	buf = io.BytesIO()
	img.save(buf, fmt, **save_kw)
	return buf.getvalue()


class TestConversion(unittest.TestCase):
	def test_prd_boundaries(self):
		# PRD: tests for 0, 2^63-1, 2^63, 2^64-1.
		cases = {0: 0, (1 << 63) - 1: (1 << 63) - 1, 1 << 63: -(1 << 63), (1 << 64) - 1: -1}
		for unsigned, signed in cases.items():
			with self.subTest(unsigned=unsigned):
				self.assertEqual(phash.to_signed(unsigned), signed)
				self.assertEqual(phash.to_unsigned(signed), unsigned)
				self.assertGreaterEqual(phash.to_signed(unsigned), phash.INT64_MIN)
				self.assertLessEqual(phash.to_signed(unsigned), phash.INT64_MAX)

	def test_hex(self):
		self.assertEqual(phash.to_hex(HIGH), "f0f0f0f0f0f0f0f0")
		self.assertEqual(phash.to_unsigned("f0f0f0f0f0f0f0f0"), HIGH)
		self.assertEqual(phash.to_unsigned("0xF0F0F0F0F0F0F0F0"), HIGH)
		self.assertEqual(phash.to_hex(phash.to_signed(HIGH)), "f0f0f0f0f0f0f0f0")
		self.assertEqual(phash.to_hex(0), "0" * 16)

	def test_out_of_range(self):
		for bad, exc in (
			(1 << 64, ValueError),
			(-(1 << 63) - 1, ValueError),
			("1" * 17, ValueError),
			("", ValueError),
			(1.5, TypeError),
			(True, TypeError),
		):
			with self.subTest(bad=bad), self.assertRaises(exc):
				phash.to_unsigned(bad)

	def test_hamming_mixed_representations(self):
		near = flip(HIGH, 3)
		self.assertEqual(phash.hamming(HIGH, near), 3)
		self.assertEqual(phash.hamming(phash.to_signed(HIGH), phash.to_signed(near)), 3)
		self.assertEqual(phash.hamming(phash.to_hex(HIGH), phash.to_signed(near)), 3)
		self.assertEqual(phash.hamming(HIGH, LOW), 64)
		self.assertEqual(phash.hamming(-1, 0), 64)

	def test_signed_xor_matches_sql_bit_count(self):
		a, b = phash.to_signed(HIGH), phash.to_signed(flip(HIGH, 5))
		self.assertEqual(((a ^ b) & phash.UINT64_MASK).bit_count(), 5)


class TestCompute(unittest.TestCase):
	def test_size_and_range(self):
		value, w, h = phash.compute(photo(1))
		self.assertEqual((w, h), (320, 240))
		self.assertTrue(0 <= value <= phash.UINT64_MASK)

	def test_same_photo_recompressed_is_near(self):
		original, _, _ = phash.compute(photo(2, size=(1600, 1200)))
		smaller_jpeg, w, _ = phash.compute(photo(2, size=(800, 600), fmt="JPEG", quality=60))
		self.assertEqual(w, 800)
		self.assertLessEqual(phash.hamming(original, smaller_jpeg), 6)

	def test_different_photos_are_far(self):
		hashes = [phash.compute(photo(seed))[0] for seed in range(10, 16)]
		for i, a in enumerate(hashes):
			for b in hashes[i + 1 :]:
				self.assertGreater(phash.hamming(a, b), 6)

	def test_exif_rotation_is_applied(self):
		img = Image.open(io.BytesIO(photo(3)))
		exif = img.getexif()
		exif[0x0112] = 6  # Orientation: rotate 90 CW when displayed
		buf = io.BytesIO()
		img.save(buf, "JPEG", exif=exif.tobytes(), quality=95)
		_, w, h = phash.compute(buf.getvalue())
		self.assertEqual((w, h), (240, 320))

	def test_not_an_image(self):
		with self.assertRaises(ValueError):
			phash.compute(b"not an image")
