"""Account screen endpoints."""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from aqar.api.auth import _require_app_user, profile
from aqar.auth import deletion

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


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=5, seconds=3600)
def delete_account(confirm: str | None = None) -> dict:
	"""Delete the signed-in account (store requirement). `confirm` must be "DELETE"
	so a stray call can't do it. See aqar/auth/deletion.py for what is kept."""
	app_user = _require_app_user()
	if confirm != "DELETE":
		frappe.throw(_("لازم تأكد إنك عايز تمسح الحساب."), frappe.ValidationError)
	deletion.delete_account(app_user)
	return {"ok": True}
