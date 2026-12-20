"""Duplicate check for one draft listing against the units in the database.

Steps (docs/PRD.md, "نظام منع التكرار"):
  1. Blocking: active units in the same geohash7 cell or its 8 neighbours, with
     the same bedrooms and area within +/-15%.
  2. Image candidates from anywhere: units with a photo within the Hamming
     threshold of a new photo, via BIT_COUNT(a ^ b) in SQL.
  3. Score each candidate with aqar.dedup.scoring and pick a decision.

Photos that appear in too many units (developer renders) are marked generic
and ignored for both candidate search and the image signal.

Runs inside the dedup background job: it reads `tabListing Image`.phash, which
the job fills first.
"""

from __future__ import annotations

import frappe

from aqar import settings
from aqar.dedup import phash, scoring
from aqar.utils import geohash

AREA_BLOCKING_TOLERANCE = 0.15
MAX_CANDIDATES = 50
# How many scored candidates we keep on the Listing (and send to ops review).
KEEP_RESULTS = 5
# Listings in these states don't describe a unit any more (or not yet).
DEAD_STATUSES = ("draft", "removed")


def load_config() -> scoring.DedupConfig:
	"""Weights and thresholds from App Settings (PRD defaults when empty)."""
	return scoring.DedupConfig(
		weight_images=float(settings.get("dedup_weight_images")),
		weight_distance=float(settings.get("dedup_weight_distance")),
		weight_floor_area=float(settings.get("dedup_weight_floor_area")),
		weight_description=float(settings.get("dedup_weight_description")),
		weight_identity=float(settings.get("dedup_weight_identity")),
		hamming_threshold=int(settings.get("dedup_hamming_max")),
		generic_min_units=int(settings.get("dedup_generic_min_units")),
		auto_attach_threshold=float(settings.get("dedup_auto_attach_min")),
		review_threshold=float(settings.get("dedup_manual_review_min")),
	)


# ---------------------------------------------------------------------------
# SQL helpers
# ---------------------------------------------------------------------------


def listing_phashes(listing: str) -> list[dict]:
	"""The listing's photos with their stored (signed) pHash, in order."""
	return frappe.db.sql(
		"""select name, phash, is_generic from `tabListing Image`
		where parenttype = 'Listing' and parent = %s order by sort_order, idx""",
		listing,
		as_dict=True,
	)


def units_with_similar_image(
	signed_hash: int, max_distance: int, exclude_listing: str | None = None
) -> set[str]:
	"""Active units that have a photo within `max_distance` bits of this hash."""
	rows = frappe.db.sql(
		"""select distinct l.unit
		from `tabListing Image` i
		join `tabListing` l on l.name = i.parent and i.parenttype = 'Listing'
		join `tabProperty Unit` u on u.name = l.unit
		where i.phash is not null
			and bit_count(i.phash ^ %(h)s) <= %(d)s
			and l.status not in %(dead)s
			and l.name != %(exclude)s
			and u.status = 'active'
		limit %(limit)s""",
		{
			"h": signed_hash,
			"d": max_distance,
			"dead": DEAD_STATUSES,
			"exclude": exclude_listing or "",
			"limit": MAX_CANDIDATES + 1,
		},
	)
	return {r[0] for r in rows}


def mark_generic_images(listing: str, config: scoring.DedupConfig) -> list[int]:
	"""Flag the listing's photos seen in >= generic_min_units units. Returns their unsigned hashes."""
	generic = []
	for row in listing_phashes(listing):
		if row.phash is None:
			continue
		units = units_with_similar_image(row.phash, config.hamming_threshold, exclude_listing=listing)
		is_generic = len(units) >= config.generic_min_units
		if is_generic != bool(row.is_generic):
			frappe.db.set_value(
				"Listing Image", row.name, "is_generic", int(is_generic), update_modified=False
			)
		if is_generic:
			generic.append(phash.to_unsigned(row.phash))
	return generic


def blocking_candidates(lat, lng, bedrooms, area_sqm) -> set[str]:
	if lat in (None, "") or lng in (None, "") or bedrooms is None or not area_sqm:
		return set()
	cells = geohash.neighbours(geohash.encode(float(lat), float(lng), 7))
	lo, hi = area_sqm * (1 - AREA_BLOCKING_TOLERANCE), area_sqm * (1 + AREA_BLOCKING_TOLERANCE)
	return set(
		frappe.get_all(
			"Property Unit",
			# Not "between": Frappe v15 only builds it properly for date fields.
			filters=[
				["geohash7", "in", cells],
				["bedrooms", "=", int(bedrooms)],
				["area_sqm", ">=", lo],
				["area_sqm", "<=", hi],
				["status", "=", "active"],
			],
			pluck="name",
			limit=MAX_CANDIDATES,
			ignore_permissions=True,
		)
	)


def image_candidates(listing: str, generic: list[int], config: scoring.DedupConfig) -> set[str]:
	units: set[str] = set()
	for row in listing_phashes(listing):
		if row.phash is None or phash.to_unsigned(row.phash) in generic:
			continue
		units |= units_with_similar_image(row.phash, config.hamming_threshold, exclude_listing=listing)
	return units


# ---------------------------------------------------------------------------
# Features
# ---------------------------------------------------------------------------


def advertiser_phone(app_user: str | None) -> str | None:
	return frappe.db.get_value("App User", app_user, "phone") if app_user else None


def listing_features(doc, data: dict) -> scoring.ListingFeatures:
	"""`data` is the cleaned review data saved by listing.check_duplicates."""
	embedding = frappe.parse_json(doc.description_embedding) if doc.description_embedding else None
	return scoring.ListingFeatures(
		phashes=[r.phash for r in listing_phashes(doc.name) if r.phash is not None],
		lat=data.get("lat"),
		lng=data.get("lng"),
		floor=data.get("floor"),
		area_sqm=data.get("area_sqm"),
		description_embedding=embedding or None,
		advertiser_phone=advertiser_phone(doc.advertiser),
		compound=data.get("compound"),
		building_no=data.get("building_no"),
	)


def unit_features(unit: str) -> tuple[scoring.UnitFeatures, list[dict]]:
	"""The unit plus everything its live listings say about it."""
	u = frappe.db.get_value(
		"Property Unit", unit, ["lat", "lng", "floor", "area_sqm", "compound", "building_no"], as_dict=True
	)
	listings = frappe.get_all(
		"Listing",
		filters={"unit": unit, "status": ["not in", DEAD_STATUSES]},
		fields=["name", "advertiser", "description_embedding"],
		ignore_permissions=True,
	)
	hashes = []
	if listings:
		hashes = frappe.db.sql_list(
			"""select phash from `tabListing Image`
			where parenttype = 'Listing' and parent in %s and phash is not null""",
			[tuple(r.name for r in listings)],
		)
	embeddings = [frappe.parse_json(r.description_embedding) for r in listings if r.description_embedding]
	features = scoring.UnitFeatures(
		phashes=hashes,
		lat=u.lat,
		lng=u.lng,
		floor=u.floor if u.floor is not None else None,
		area_sqm=u.area_sqm,
		description_embeddings=[e for e in embeddings if e],
		advertiser_phones=[p for p in (advertiser_phone(r.advertiser) for r in listings) if p],
		compound=u.compound,
		building_no=u.building_no,
	)
	return features, listings


# ---------------------------------------------------------------------------
# The check
# ---------------------------------------------------------------------------


def evaluate(doc, data: dict, config: scoring.DedupConfig | None = None) -> dict:
	"""Score the draft listing against every candidate unit.

	Returns {"decision", "score", "unit", "own_listing", "candidates": [...]}
	where candidates are the best KEEP_RESULTS, highest score first.
	"""
	config = config or load_config()
	generic = mark_generic_images(doc.name, config)
	units = blocking_candidates(data.get("lat"), data.get("lng"), data.get("bedrooms"), data.get("area_sqm"))
	units |= image_candidates(doc.name, generic, config)
	units.discard(doc.unit)

	new = listing_features(doc, data)
	scored = []
	for unit in units:
		features, listings = unit_features(unit)
		result = scoring.score_candidate(new, features, generic, config)
		own = next((r.name for r in listings if r.advertiser == doc.advertiser), None)
		scored.append(
			{
				"unit": unit,
				"score": result.score,
				"decision": result.decision,
				"signals": result.signals,
				"own_listing": own,
			}
		)
	scored.sort(key=lambda c: c["score"], reverse=True)
	kept = scored[:KEEP_RESULTS]

	# The same advertiser re-posting the same unit wins over everything else.
	blocked = next((c for c in scored if c["decision"] == scoring.BLOCK_SAME_ADVERTISER), None)
	best = blocked or (kept[0] if kept else None)
	if not best or best["decision"] == scoring.NEW_UNIT:
		return {
			"decision": scoring.NEW_UNIT,
			"score": best["score"] if best else 0,
			"unit": None,
			"own_listing": None,
			"candidates": kept,
			"generic_images": len(generic),
		}
	return {
		"decision": best["decision"],
		"score": best["score"],
		"unit": best["unit"],
		"own_listing": best["own_listing"] if best["decision"] == scoring.BLOCK_SAME_ADVERTISER else None,
		"candidates": kept,
		"generic_images": len(generic),
	}
