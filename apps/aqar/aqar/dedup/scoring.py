"""Duplicate score between a new listing and a candidate Property Unit.

Pure Python, no Frappe imports, so it can be unit tested on its own and
called from the dedup background job. The job loads the data, builds
``ListingFeatures`` / ``UnitFeatures``, reads weights and thresholds from
App Settings into ``DedupConfig`` and calls ``score_candidate``.

Spec: docs/PRD.md, section "نظام منع التكرار".

pHash notes
-----------
imagehash produces a 64-bit hash. As an unsigned integer it can be as large
as 2**64 - 1, which does not fit in MariaDB's signed BIGINT. We store it as
a signed BIGINT (two's complement, see ``phash_to_signed``) so that
``BIT_COUNT(a ^ b)`` in SQL still gives the right Hamming distance, and every
helper here accepts signed ints, unsigned ints or 16-char hex strings.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

UINT64_MASK = (1 << 64) - 1
INT64_MIN = -(1 << 63)
INT64_MAX = (1 << 63) - 1

# Decisions, matching Listing.dedup_decision.
ATTACH_TO_UNIT = "attach_to_unit"
MANUAL_REVIEW = "manual_review"
NEW_UNIT = "new_unit"
BLOCK_SAME_ADVERTISER = "block_same_advertiser"


# ---------------------------------------------------------------------------
# pHash helpers
# ---------------------------------------------------------------------------

PHash = int | str


def phash_to_unsigned(value: PHash) -> int:
	"""Normalise a pHash (signed int, unsigned int or hex string) to 0..2**64-1."""
	if isinstance(value, bool):
		raise TypeError("pHash cannot be a bool")
	if isinstance(value, str):
		text = value.strip().lower()
		text = text.removeprefix("0x")
		if not text or len(text) > 16:
			raise ValueError(f"pHash hex must be 1-16 hex digits, got {value!r}")
		return int(text, 16)
	if isinstance(value, int):
		if value < INT64_MIN or value > UINT64_MASK:
			raise ValueError(f"pHash out of 64-bit range: {value}")
		return value & UINT64_MASK
	raise TypeError(f"Unsupported pHash type: {type(value).__name__}")


def phash_to_signed(value: PHash) -> int:
	"""Convert a pHash to the signed 64-bit int stored in a MariaDB BIGINT."""
	unsigned = phash_to_unsigned(value)
	return unsigned - (1 << 64) if unsigned > INT64_MAX else unsigned


def phash_to_hex(value: PHash) -> str:
	"""16-char lowercase hex, the same format as ``str(imagehash.phash(img))``."""
	return f"{phash_to_unsigned(value):016x}"


def hamming_distance(a: PHash, b: PHash) -> int:
	"""Number of differing bits between two 64-bit pHashes (0..64)."""
	return (phash_to_unsigned(a) ^ phash_to_unsigned(b)).bit_count()


# ---------------------------------------------------------------------------
# Inputs and config
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DedupConfig:
	"""Weights and thresholds. Defaults are the PRD's starting values."""

	weight_images: float = 40
	weight_distance: float = 20
	weight_floor_area: float = 15
	weight_description: float = 15
	weight_identity: float = 10

	hamming_threshold: int = 6  # images match when distance <= this
	distance_full_m: float = 30  # full distance points below this
	distance_zero_m: float = 300  # zero distance points at or beyond this
	floor_area_tolerance: float = 0.05  # +/- 5% area for the floor signal
	generic_min_units: int = 6  # image in more than 5 units => generic

	auto_attach_threshold: float = 75  # >= attach
	review_threshold: float = 45  # >= review, below => new unit

	@property
	def max_score(self) -> float:
		return (
			self.weight_images
			+ self.weight_distance
			+ self.weight_floor_area
			+ self.weight_description
			+ self.weight_identity
		)


DEFAULT_CONFIG = DedupConfig()


@dataclass
class ListingFeatures:
	"""What we know about the new listing."""

	phashes: Sequence[PHash] = ()
	lat: float | None = None
	lng: float | None = None
	floor: int | None = None
	area_sqm: float | None = None
	description_embedding: Sequence[float] | None = None
	advertiser_phone: str | None = None
	compound: str | None = None
	building_no: str | None = None


@dataclass
class UnitFeatures:
	"""What we know about a candidate Property Unit and its listings."""

	phashes: Sequence[PHash] = ()
	lat: float | None = None
	lng: float | None = None
	floor: int | None = None
	area_sqm: float | None = None
	description_embeddings: Sequence[Sequence[float]] = ()
	advertiser_phones: Iterable[str] = ()
	compound: str | None = None
	building_no: str | None = None


@dataclass
class ScoreResult:
	score: float
	decision: str
	signals: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Signals
# ---------------------------------------------------------------------------


def image_signal(
	new_phashes: Sequence[PHash],
	unit_phashes: Sequence[PHash],
	generic_phashes: Iterable[PHash] = (),
	config: DedupConfig | None = None,
) -> dict:
	"""Share of the new (non-generic) images with a near match in the unit."""
	config = config or DEFAULT_CONFIG
	generic = [phash_to_unsigned(h) for h in generic_phashes]

	def is_generic(h: int) -> bool:
		return any((h ^ g).bit_count() <= config.hamming_threshold for g in generic)

	new = [h for h in map(phash_to_unsigned, new_phashes) if not is_generic(h)]
	unit = [h for h in map(phash_to_unsigned, unit_phashes) if not is_generic(h)]
	ignored = len(new_phashes) - len(new)

	if not new or not unit:
		return {"points": 0.0, "matched": 0, "compared": len(new), "generic_ignored": ignored}

	matched = sum(1 for h in new if any((h ^ u).bit_count() <= config.hamming_threshold for u in unit))
	ratio = matched / len(new)
	return {
		"points": ratio * config.weight_images,
		"matched": matched,
		"compared": len(new),
		"generic_ignored": ignored,
	}


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
	"""Great-circle distance in metres."""
	r = 6_371_000.0
	p1, p2 = math.radians(lat1), math.radians(lat2)
	dp = p2 - p1
	dl = math.radians(lng2 - lng1)
	a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
	return 2 * r * math.asin(math.sqrt(a))


def distance_signal(listing: ListingFeatures, unit: UnitFeatures, config: DedupConfig | None = None) -> dict:
	"""Full points under 30 m, linear down to 0 at 300 m. Unknown location => 0."""
	config = config or DEFAULT_CONFIG
	if None in (listing.lat, listing.lng, unit.lat, unit.lng):
		return {"points": 0.0, "distance_m": None}
	d = haversine_m(listing.lat, listing.lng, unit.lat, unit.lng)
	if d < config.distance_full_m:
		factor = 1.0
	elif d >= config.distance_zero_m:
		factor = 0.0
	else:
		factor = (config.distance_zero_m - d) / (config.distance_zero_m - config.distance_full_m)
	return {"points": factor * config.weight_distance, "distance_m": round(d, 1)}


def area_within(a: float | None, b: float | None, tolerance: float) -> bool:
	if not a or not b or a <= 0 or b <= 0:
		return False
	return abs(a - b) <= tolerance * max(a, b)


def floor_area_signal(
	listing: ListingFeatures, unit: UnitFeatures, config: DedupConfig | None = None
) -> dict:
	"""Same floor and area within 5%. Unknown floor gives half; a different floor gives 0."""
	config = config or DEFAULT_CONFIG
	area_ok = area_within(listing.area_sqm, unit.area_sqm, config.floor_area_tolerance)
	if listing.floor is None or unit.floor is None:
		floor_state = "unknown"
	elif int(listing.floor) == int(unit.floor):
		floor_state = "same"
	else:
		floor_state = "different"

	if not area_ok or floor_state == "different":
		points = 0.0
	elif floor_state == "same":
		points = config.weight_floor_area
	else:
		points = config.weight_floor_area / 2
	return {"points": points, "floor": floor_state, "area_match": area_ok}


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
	if len(a) != len(b):
		raise ValueError("Embeddings must have the same length")
	dot = sum(x * y for x, y in zip(a, b))
	na = math.sqrt(sum(x * x for x in a))
	nb = math.sqrt(sum(y * y for y in b))
	if na == 0 or nb == 0:
		return 0.0
	return dot / (na * nb)


def description_signal(
	listing: ListingFeatures, unit: UnitFeatures, config: DedupConfig | None = None
) -> dict:
	"""Best cosine similarity against the unit's listings, x15. Negative clamps to 0."""
	config = config or DEFAULT_CONFIG
	if not listing.description_embedding or not unit.description_embeddings:
		return {"points": 0.0, "cosine": None}
	best = max(cosine_similarity(listing.description_embedding, e) for e in unit.description_embeddings if e)
	clamped = min(max(best, 0.0), 1.0)
	return {"points": clamped * config.weight_description, "cosine": round(best, 4)}


def _norm(text: str | None) -> str:
	return " ".join(str(text).split()).casefold() if text else ""


def normalize_phone(phone: str | None) -> str:
	"""Digits only, Egyptian mobiles reduced to the 10-digit national form (1xxxxxxxxx)."""
	digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
	for prefix in ("0020", "20", "0"):
		if digits.startswith(prefix) and len(digits) - len(prefix) == 10:
			return digits[len(prefix) :]
	return digits


def identity_signal(listing: ListingFeatures, unit: UnitFeatures, config: DedupConfig | None = None) -> dict:
	"""10 if the same advertiser phone, or the same compound + building number."""
	config = config or DEFAULT_CONFIG
	phone = normalize_phone(listing.advertiser_phone)
	same_advertiser = bool(phone) and phone in {normalize_phone(p) for p in unit.advertiser_phones}
	same_building = bool(
		_norm(listing.compound)
		and _norm(listing.building_no)
		and _norm(listing.compound) == _norm(unit.compound)
		and _norm(listing.building_no) == _norm(unit.building_no)
	)
	points = config.weight_identity if (same_advertiser or same_building) else 0.0
	return {"points": points, "same_advertiser": same_advertiser, "same_building": same_building}


# ---------------------------------------------------------------------------
# Score and decision
# ---------------------------------------------------------------------------


def decide(score: float, config: DedupConfig | None = None) -> str:
	config = config or DEFAULT_CONFIG
	if score >= config.auto_attach_threshold:
		return ATTACH_TO_UNIT
	if score >= config.review_threshold:
		return MANUAL_REVIEW
	return NEW_UNIT


def score_candidate(
	listing: ListingFeatures,
	unit: UnitFeatures,
	generic_phashes: Iterable[PHash] = (),
	config: DedupConfig | None = None,
) -> ScoreResult:
	"""Score a new listing against one candidate unit and pick a decision.

	Special cases from the PRD:
	- Same advertiser and a score that would auto-attach: block, and point the
	  advertiser to edit their existing listing.
	- Both floors known and different (twin units in one building): the floor
	  signal is 0, and the decision is capped at manual review.
	- Generic (developer render) images are ignored in the image signal.
	"""
	config = config or DEFAULT_CONFIG
	generic_phashes = list(generic_phashes)
	signals = {
		"images": image_signal(listing.phashes, unit.phashes, generic_phashes, config),
		"distance": distance_signal(listing, unit, config),
		"floor_area": floor_area_signal(listing, unit, config),
		"description": description_signal(listing, unit, config),
		"identity": identity_signal(listing, unit, config),
	}
	raw = sum(s["points"] for s in signals.values())
	# Rescale so the score stays 0-100 even if weights in App Settings don't sum to 100.
	score = raw * 100 / config.max_score if config.max_score else 0.0
	score = round(min(max(score, 0.0), 100.0), 2)
	for s in signals.values():
		s["points"] = round(s["points"], 2)

	decision = decide(score, config)
	if decision == ATTACH_TO_UNIT:
		if signals["identity"]["same_advertiser"]:
			decision = BLOCK_SAME_ADVERTISER
		elif signals["floor_area"]["floor"] == "different":
			decision = MANUAL_REVIEW

	return ScoreResult(score=score, decision=decision, signals=signals)


def find_generic_phashes(images: Iterable[tuple[str, PHash]], config: DedupConfig | None = None) -> set[int]:
	"""Return the (unsigned) pHashes that near-match images in more than 5 units.

	``images`` is (unit_id, phash) pairs. O(n^2), meant for small batches and
	tests; in production run the same check in SQL with BIT_COUNT.
	"""
	config = config or DEFAULT_CONFIG
	pairs = [(unit_id, phash_to_unsigned(h)) for unit_id, h in images]
	generic: set[int] = set()
	for _, h in pairs:
		units = {uid for uid, other in pairs if (h ^ other).bit_count() <= config.hamming_threshold}
		if len(units) >= config.generic_min_units:
			generic.add(h)
	return generic
