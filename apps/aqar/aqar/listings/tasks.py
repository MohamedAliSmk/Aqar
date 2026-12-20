"""Scheduled jobs for listings."""

import frappe
from frappe.utils import today


def expire_listings():
	"""Daily: active listings past expires_on become expired (PRD FR-5: 30 days).

	Saved one by one so the Listing hooks run (counts, canonical listing, search index).
	Guess: the renewal reminder before expiry isn't sent yet; it needs an
	approved WhatsApp template (see docs/PRD.md open questions on the app name).
	"""
	names = frappe.get_all(
		"Listing",
		filters={"status": "active", "expires_on": ["<", today()]},
		pluck="name",
		ignore_permissions=True,
	)
	for name in names:
		try:
			doc = frappe.get_doc("Listing", name)
			doc.status = "expired"
			doc.flags.ignore_permissions = True
			doc.save()
			frappe.db.commit()
		except Exception:  # noqa: BLE001 -- one bad row shouldn't stop the rest
			frappe.db.rollback()
			frappe.log_error(
				title=f"Listing expiry failed: {name}", reference_doctype="Listing", reference_name=name
			)
	return names
