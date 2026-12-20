"""Store apps register their push token here (frontend/src/lib/push.ts)."""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from aqar.api.auth import _require_app_user
from aqar.messaging import push


def _token_or_throw(token) -> str:
	token = str(token or "").strip()
	if not token or len(token) > push.MAX_TOKEN_LENGTH or any(c.isspace() for c in token):
		frappe.throw(_("بيانات الجهاز مش صحيحة."), frappe.ValidationError)
	return token


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=30, seconds=3600)
def register(token: str, platform: str) -> dict:
	"""Receive notifications on this phone. Moving a token to a new account is allowed
	(same phone, different login)."""
	app_user = _require_app_user()
	token = _token_or_throw(token)
	if platform not in push.PLATFORMS:
		frappe.throw(_("نوع الجهاز مش معروف."), frappe.ValidationError)
	push.register(app_user, token, platform)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def unregister(token: str) -> dict:
	"""Stop notifications on this phone (called on logout)."""
	app_user = _require_app_user()
	return {"ok": push.unregister(app_user, _token_or_throw(token))}
