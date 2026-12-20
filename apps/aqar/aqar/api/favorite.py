"""Favorites (PRD screen 10): save units, list them."""

import frappe
from frappe import _

from aqar.api.auth import _require_app_user
from aqar.api.search import card
from aqar.search import documents

MAX_FAVORITES = 200


@frappe.whitelist(methods=["POST"])
def toggle(unit: str) -> dict:
	"""Add the unit to the user's favorites, or remove it if it's already there."""
	me = _require_app_user()
	if not unit or not frappe.db.exists("Property Unit", unit):
		frappe.throw(_("الشقة دي مش موجودة."), frappe.DoesNotExistError)
	existing = frappe.db.get_value("Favorite", {"user": me, "unit": unit}, "name")
	if existing:
		frappe.delete_doc("Favorite", existing, ignore_permissions=True)
		return {"unit": unit, "favorite": False}
	if frappe.db.count("Favorite", {"user": me}) >= MAX_FAVORITES:
		frappe.throw(_("المفضلة مليانة. شيل شقق قديمة الأول."), frappe.ValidationError)
	frappe.get_doc({"doctype": "Favorite", "user": me, "unit": unit}).insert(ignore_permissions=True)
	return {"unit": unit, "favorite": True}


@frappe.whitelist(methods=["GET"])
def mine() -> dict:
	"""Saved units, newest first. Units that were rented, sold or withdrawn come back as unavailable."""
	me = _require_app_user()
	units = frappe.get_all(
		"Favorite", filters={"user": me}, pluck="unit", order_by="creation desc", ignore_permissions=True
	)
	results, unavailable = [], []
	for unit in units:
		doc = documents.unit_document(unit)
		if doc:
			results.append(card(doc))
		else:
			unavailable.append(unit)
	return {"results": results, "unavailable": unavailable}
