"""The search document for one Property Unit.

Search returns units, not listings (PRD FR-2), so one document per unit
carries what the results list, the map and the filters need. Per-listing
values (price, furnished, owner) are folded into the unit: the cheapest active
price per purpose, "furnished" if any active listing is, "has_owner" if the
owner advertises it (owner first on ties).

A unit is searchable only while it is active and has at least one active
listing; otherwise unit_document() returns None and the unit leaves the index.
"""

import frappe
from frappe.utils import get_datetime

UNIT_FIELDS = [
	"name",
	"status",
	"governorate",
	"city",
	"district",
	"compound",
	"floor",
	"lat",
	"lng",
	"property_type",
	"area_sqm",
	"bedrooms",
	"bathrooms",
	"finishing",
	"canonical_listing",
	"amenities",
]
LISTING_FIELDS = ["name", "purpose", "price_egp", "furnished", "advertiser_role", "title", "creation"]


def active_listings(unit: str) -> list[dict]:
	return frappe.get_all(
		"Listing",
		filters={"unit": unit, "status": "active"},
		fields=LISTING_FIELDS,
		order_by="creation asc",
		ignore_permissions=True,
	)


def cover_of(listing: str | None) -> str | None:
	if not listing:
		return None
	return frappe.db.get_value(
		"Listing Image",
		{"parent": listing, "parenttype": "Listing", "parentfield": "images"},
		"file_url",
		order_by="is_cover desc, sort_order asc",
	)


def _min(values) -> float | None:
	values = [float(v) for v in values if v]
	return min(values) if values else None


def pick_canonical(canonical_listing: str | None, listings: list[dict]) -> dict | None:
	"""The unit's canonical listing among `listings`, or the one it should be.

	Same rule as dedup.units.refresh_canonical: owner first, then the oldest.
	"""
	if not listings:
		return None
	found = next((r for r in listings if r["name"] == canonical_listing), None)
	if found:
		return found
	return min(listings, key=lambda r: (r["advertiser_role"] != "owner", get_datetime(r["creation"])))


def build(unit: dict, listings: list[dict], cover: str | None) -> dict | None:
	"""Pure part of unit_document(): fold the unit and its active listings into one document."""
	if unit.get("status") != "active" or not listings:
		return None
	canonical = pick_canonical(unit.get("canonical_listing"), listings)
	purposes = sorted({r["purpose"] for r in listings if r.get("purpose")})
	newest = max(get_datetime(r["creation"]) for r in listings)
	amenities = unit.get("amenities")
	if isinstance(amenities, str):
		amenities = frappe.parse_json(amenities) if amenities else []
	doc = {
		"id": unit["name"],
		"title": canonical.get("title") or "",
		"governorate": unit.get("governorate") or None,
		"city": unit.get("city") or None,
		"district": unit.get("district") or None,
		"compound": unit.get("compound") or None,
		"property_type": unit.get("property_type") or None,
		"finishing": unit.get("finishing") or None,
		"floor": unit.get("floor"),
		"area_sqm": float(unit["area_sqm"]) if unit.get("area_sqm") else None,
		"bedrooms": unit.get("bedrooms"),
		"bathrooms": unit.get("bathrooms"),
		"amenities": amenities or [],
		"purposes": purposes,
		"rent_price": _min(r["price_egp"] for r in listings if r["purpose"] == "rent"),
		"sale_price": _min(r["price_egp"] for r in listings if r["purpose"] == "sale"),
		"price_min": _min(r["price_egp"] for r in listings),
		"furnished": any(bool(r.get("furnished")) for r in listings),
		"has_owner": any(r.get("advertiser_role") == "owner" for r in listings),
		"listings_count": len(listings),
		"published_at": int(newest.timestamp()),
		"cover": cover,
	}
	if unit.get("lat") or unit.get("lng"):
		doc["_geo"] = {"lat": float(unit["lat"]), "lng": float(unit["lng"])}
	return doc


def unit_document(unit: str) -> dict | None:
	"""The unit's search document from the database, or None if it shouldn't be searchable."""
	row = frappe.db.get_value("Property Unit", unit, UNIT_FIELDS, as_dict=True)
	if not row:
		return None
	listings = active_listings(unit)
	if not listings:
		return None
	cover = cover_of(pick_canonical(row.canonical_listing, listings)["name"])
	return build(row, listings, cover)
