"""Phone OTP login for the app (PRD: auth.send_otp / auth.verify_otp).

Flow: send_otp(phone) -> code arrives on WhatsApp (SMS fallback) ->
verify_otp(phone, code) -> {"token": "key:secret"} -> client sends
`Authorization: token key:secret` on every call.
"""

import re

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from aqar.auth import otp
from aqar.auth.users import get_or_create_app_user, issue_token, rotate_secret
from aqar.permissions import app_user_for
from aqar.utils.phone import InvalidPhone, normalize_phone

_CODE = re.compile(rf"^\d{{{otp.CODE_LENGTH}}}$")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _phone_or_throw(phone) -> str:
	try:
		return normalize_phone(phone)
	except InvalidPhone:
		frappe.throw(_("رقم الموبايل مش صحيح. اكتبه كده: 01xxxxxxxxx"), frappe.ValidationError)


def profile(app_user_name: str) -> dict:
	doc = frappe.get_doc("App User", app_user_name)
	return {
		"phone": doc.phone,
		"full_name": doc.full_name or "",
		"role": doc.role,
		"verified": bool(doc.verified),
		"active_listings_count": doc.active_listings_count or 0,
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=3600)  # per IP, on top of the per-phone limit
def send_otp(phone: str) -> dict:
	"""Send a login code to an Egyptian mobile number. 3 sends per phone per hour."""
	phone = _phone_or_throw(phone)
	result = otp.issue(phone)
	return {"phone": phone, **result}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=60, seconds=3600)
def verify_otp(phone: str, code: str) -> dict:
	"""Check the code; on success create the account if needed and return a token."""
	phone = _phone_or_throw(phone)
	code = str(code or "").strip().translate(_ARABIC_DIGITS)
	if not _CODE.match(code):
		frappe.throw(_("الكود لازم يكون {0} أرقام.").format(otp.CODE_LENGTH), frappe.ValidationError)
	if not otp.verify(phone, code):
		frappe.throw(_("الكود غلط أو خلص وقته. اطلب كود جديد."), frappe.AuthenticationError)

	app_user, created = get_or_create_app_user(phone)
	return {"token": issue_token(app_user.user), "is_new": created, "user": profile(app_user.name)}


def _require_app_user() -> str:
	name = app_user_for()
	if not name:
		frappe.throw(_("لازم تسجّل الدخول الأول."), frappe.PermissionError)
	return name


@frappe.whitelist(methods=["GET"])
def me() -> dict:
	"""The signed-in app user's profile."""
	return profile(_require_app_user())


@frappe.whitelist(methods=["POST"])
def logout() -> dict:
	"""Sign out on every device by rotating the API secret."""
	_require_app_user()
	rotate_secret(frappe.session.user)
	return {"ok": True}
