"""Ops review queue for possible duplicates (PRD: 45-74 score -> manual review).

A listing in manual review is published on its own new Property Unit with
status "review", plus one pending Dedup Candidate per existing unit it might
duplicate. Ops look at both sets of photos side by side (Desk page
"dedup-review") and either:
  - merge: the listing moves to the existing unit, its temporary unit is
    deleted, and the listing goes live;
  - keep separate: the candidate is closed. Once no candidate is pending, the
    listing goes live on its own unit.
"""

import frappe
from frappe import _
from frappe.utils import cint

from aqar.dedup import units as dedup_units

OPS_ROLES = ("Ops Agent", "System Manager")
ACTIONS = ("merge", "keep_separate")
MAX_PHOTOS = 12


def _require_ops():
	# Not frappe.only_for: it lets everyone through while tests run.
	if not set(frappe.get_roles()) & set(OPS_ROLES):
		frappe.throw(_("Only the ops team can review duplicates."), frappe.PermissionError)


def _photos(listings: list[str]) -> list[str]:
	if not listings:
		return []
	return frappe.get_all(
		"Listing Image",
		filters={"parent": ["in", listings], "parenttype": "Listing"},
		pluck="file_url",
		order_by="parent asc, sort_order asc",
		limit=MAX_PHOTOS,
		ignore_permissions=True,
	)


UNIT_FIELDS = ["name", "district", "city", "compound", "floor", "area_sqm", "bedrooms", "lat", "lng"]


def _unit_card(unit: str, exclude_listing: str | None = None) -> dict:
	u = frappe.db.get_value("Property Unit", unit, UNIT_FIELDS, as_dict=True) or {"name": unit}
	listings = frappe.get_all(
		"Listing",
		filters={
			"unit": unit,
			"status": ["in", ("active", "review", "expired")],
			"name": ["!=", exclude_listing or ""],
		},
		fields=["name", "title", "advertiser_role", "price_egp", "purpose", "status"],
		order_by="creation asc",
		ignore_permissions=True,
	)
	return {**u, "listings": listings, "photos": _photos([r.name for r in listings])}


@frappe.whitelist(methods=["GET"])
def queue(limit: int = 20, start: int = 0) -> list[dict]:
	"""Pending candidates, oldest first, with both sides' photos."""
	_require_ops()
	limit = min(max(cint(limit) or 20, 1), 100)
	rows = frappe.get_all(
		"Dedup Candidate",
		filters={"decision": "pending"},
		fields=["name", "listing", "candidate_unit", "score", "signals", "creation"],
		order_by="creation asc",
		start=max(cint(start), 0),
		limit=limit,
	)
	out = []
	for r in rows:
		listing = frappe.db.get_value(
			"Listing",
			r.listing,
			["name", "title", "description", "price_egp", "purpose", "advertiser_role", "unit", "status"],
			as_dict=True,
		)
		if not listing:
			continue
		new_side = _unit_card(listing.unit) if listing.unit else {"listings": []}
		new_side["photos"] = _photos([listing.name])
		out.append(
			{
				"name": r.name,
				"score": r.score,
				"signals": frappe.parse_json(r.signals) if r.signals else {},
				"creation": str(r.creation),
				"listing": listing,
				"new_unit": new_side,
				"candidate_unit": _unit_card(r.candidate_unit, exclude_listing=listing.name),
			}
		)
	return out


def _activate(listing):
	listing.status = "active"
	listing.flags.ignore_permissions = True
	listing.flags.ignore_listing_limit = True  # it was counted when it entered review
	listing.save()


@frappe.whitelist(methods=["POST"])
def resolve(candidate: str, action: str) -> dict:
	"""Merge the listing into the candidate unit, or keep them separate."""
	_require_ops()
	if action not in ACTIONS:
		frappe.throw(_("Action must be merge or keep_separate"), frappe.ValidationError)
	if not frappe.db.exists("Dedup Candidate", candidate):
		frappe.throw(_("Dedup Candidate not found"), frappe.DoesNotExistError)
	cand = frappe.get_doc("Dedup Candidate", candidate)
	if cand.decision != "pending":
		frappe.throw(_("This candidate was already reviewed"), frappe.ValidationError)
	listing = frappe.get_doc("Listing", cand.listing)

	if listing.status != "review":
		# Advertiser withdrew it (or it expired): nothing to merge any more.
		cand.decision = "new"
		cand.save(ignore_permissions=True)
		return {"candidate": cand.name, "decision": cand.decision, "listing_status": listing.status}

	if action == "merge":
		if frappe.db.get_value("Property Unit", cand.candidate_unit, "status") != "active":
			frappe.throw(_("The existing unit is closed (rented/sold); keep them separate."))
		temp_unit = listing.unit
		cand.decision = "merged"
		cand.save(ignore_permissions=True)
		for other in frappe.get_all(
			"Dedup Candidate",
			filters={"listing": listing.name, "decision": "pending", "name": ["!=", cand.name]},
			pluck="name",
		):
			sibling = frappe.get_doc("Dedup Candidate", other)
			sibling.decision = "new"
			sibling.save(ignore_permissions=True)
		listing.unit = cand.candidate_unit
		listing.dedup_decision = "attach_to_unit"
		_activate(listing)
		_drop_unit_if_empty(temp_unit)
	else:
		cand.decision = "new"
		cand.save(ignore_permissions=True)
		pending = frappe.db.count("Dedup Candidate", {"listing": listing.name, "decision": "pending"})
		if not pending:
			listing.dedup_decision = "new_unit"
			_activate(listing)

	dedup_units.refresh_canonical(listing.unit)
	return {
		"candidate": cand.name,
		"decision": cand.decision,
		"listing_status": listing.status,
		"unit": listing.unit,
	}


def _drop_unit_if_empty(unit: str | None):
	"""Delete the temporary unit a reviewed listing had, if nothing else uses it."""
	if not unit or frappe.db.count("Listing", {"unit": unit}):
		return
	if frappe.db.count("Dedup Candidate", {"candidate_unit": unit}) or frappe.db.count(
		"Favorite", {"unit": unit}
	):
		frappe.db.set_value("Property Unit", unit, {"status": "archived", "canonical_listing": None})
		return
	frappe.delete_doc("Property Unit", unit, ignore_permissions=True, force=True)
