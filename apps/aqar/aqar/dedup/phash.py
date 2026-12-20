"""Perceptual hashes (pHash) for listing photos.

imagehash gives a 64-bit hash that, read as an unsigned integer, can be as
large as 2**64 - 1. MariaDB's BIGINT is signed, so we store the two's
complement value (``to_signed``) in `tabListing Image`.phash and convert back
with ``to_unsigned``. ``BIT_COUNT(a ^ b)`` in SQL gives the same Hamming
distance on the signed values, because MariaDB XORs all 64 bits.

Every helper accepts a signed int, an unsigned int or a 1-16 digit hex string.
``compute`` needs Pillow + imagehash; the rest is plain Python.
"""

from __future__ import annotations

import io

UINT64_MASK = (1 << 64) - 1
INT64_MIN = -(1 << 63)
INT64_MAX = (1 << 63) - 1
# Decompression-bomb guard: photos are resized to 1600px wide in the browser.
MAX_PIXELS = 40_000_000

PHash = int | str


def to_unsigned(value: PHash) -> int:
	"""Normalise a pHash (signed int, unsigned int or hex string) to 0..2**64-1."""
	if isinstance(value, bool):
		raise TypeError("pHash cannot be a bool")
	if isinstance(value, str):
		text = value.strip().lower().removeprefix("0x")
		if not text or len(text) > 16:
			raise ValueError(f"pHash hex must be 1-16 hex digits, got {value!r}")
		return int(text, 16)
	if isinstance(value, int):
		if value < INT64_MIN or value > UINT64_MASK:
			raise ValueError(f"pHash out of 64-bit range: {value}")
		return value & UINT64_MASK
	raise TypeError(f"Unsupported pHash type: {type(value).__name__}")


def to_signed(value: PHash) -> int:
	"""The signed 64-bit int stored in the MariaDB BIGINT column."""
	unsigned = to_unsigned(value)
	return unsigned - (1 << 64) if unsigned > INT64_MAX else unsigned


def to_hex(value: PHash) -> str:
	"""16-char lowercase hex, the same format as ``str(imagehash.phash(img))``."""
	return f"{to_unsigned(value):016x}"


def hamming(a: PHash, b: PHash) -> int:
	"""Number of differing bits between two 64-bit pHashes (0..64)."""
	return (to_unsigned(a) ^ to_unsigned(b)).bit_count()


def compute(content: bytes) -> tuple[int, int, int]:
	"""(unsigned pHash, width, height) of an image file's bytes.

	Raises ValueError for anything Pillow can't open as an image.
	"""
	import imagehash
	from PIL import Image, ImageOps, UnidentifiedImageError

	try:
		with Image.open(io.BytesIO(content)) as img:
			if img.width * img.height > MAX_PIXELS:
				raise ValueError("Image is too large")
			# Phones store rotation in EXIF; hash what people actually see.
			img = ImageOps.exif_transpose(img)
			width, height = img.size
			value = int(str(imagehash.phash(img.convert("RGB"))), 16)
	except (UnidentifiedImageError, OSError) as e:
		raise ValueError(f"Not a readable image: {e}") from e
	return value, width, height
