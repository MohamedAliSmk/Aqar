"""Account screen endpoints."""

import frappe
from frappe import _

from aqar.api.auth import _require_app_user, profile

ROLES = ("seeker", "owner", "broker")
MAX_NAME = 80


@frappe.whitelist(methods=["POST"])
def update_profile(full_name: str | None = None, role: str | None = None) -> dict:
	"""Update name and/or role (seeker / owner / broker). Returns the profile."""
	doc = frappe.get_doc("App User", _require_app_user())
	if full_name is not None:
		full_name = " ".join(str(full_name).split())
		if not full_name or len(full_name) > MAX_NAME:
			frappe.throw(_("الاسم لازم يكون من 1 لـ {0} حرف.").format(MAX_NAME), frappe.ValidationError)
		doc.full_name = full_name
	if role is not None:
		if role not in ROLES:
			frappe.throw(_("نوع الحساب مش معروف."), frappe.ValidationError)
		doc.role = role
	doc.save(ignore_permissions=True)
	return profile(doc.name)
