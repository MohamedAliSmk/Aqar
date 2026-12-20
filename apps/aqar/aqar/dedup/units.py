"""Keeping a Property Unit consistent with the listings attached to it."""

import frappe

# Statuses a unit can be closed with (PRD: after rent or sale the unit closes).
CLOSED_STATUSES = ("rented", "sold", "archived")


def refresh_canonical(unit: str | None) -> str | None:
	"""Set the unit's canonical listing: owner first, then the oldest (PRD step 5).

	Only active listings count. Returns the canonical listing name (or None).
	"""
	if not unit or not frappe.db.exists("Property Unit", unit):
		return None
	rows = frappe.get_all(
		"Listing",
		filters={"unit": unit, "status": "active"},
		fields=["name", "advertiser_role", "creation"],
		order_by="creation asc",
		ignore_permissions=True,
	)
	rows.sort(key=lambda r: (r.advertiser_role != "owner", r.creation))
	canonical = rows[0].name if rows else None
	if frappe.db.get_value("Property Unit", unit, "canonical_listing") != canonical:
		frappe.db.set_value("Property Unit", unit, "canonical_listing", canonical, update_modified=False)
	return canonical


def close_unit(unit: str, status: str) -> list[str]:
	"""Close a unit after it is rented or sold: every live listing on it expires at once.

	Returns the listings that were expired. Called by listing.update_status
	("اتأجرت") once that endpoint exists.
	"""
	if status not in CLOSED_STATUSES:
		frappe.throw(f"Unit status must be one of {CLOSED_STATUSES}")
	expired = []
	for name in frappe.get_all(
		"Listing",
		filters={"unit": unit, "status": ["in", ("active", "review")]},
		pluck="name",
		ignore_permissions=True,
	):
		doc = frappe.get_doc("Listing", name)
		doc.status = "expired"
		doc.flags.ignore_permissions = True
		doc.save()
		expired.append(name)
	frappe.db.set_value("Property Unit", unit, {"status": status, "canonical_listing": None})
	return expired
