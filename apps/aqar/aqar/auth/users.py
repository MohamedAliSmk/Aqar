"""Link phone-verified App Users to Frappe Users and issue API tokens."""

import frappe
from frappe.utils.password import get_decrypted_password

# Website users need an email; this reserved TLD (RFC 2606) can never receive mail.
PLACEHOLDER_EMAIL_DOMAIN = "phone.invalid"

ADVERTISER_ROLES = {"owner", "broker"}


def placeholder_email(phone: str) -> str:
	return f"{phone.lstrip('+')}@{PLACEHOLDER_EMAIL_DOMAIN}"


def get_or_create_app_user(phone: str) -> tuple["frappe.model.document.Document", bool]:
	"""Return (App User, created). Creates the Frappe User too, as a Website User."""
	name = frappe.db.get_value("App User", {"phone": phone})
	if name:
		app_user = frappe.get_doc("App User", name)
		if not app_user.verified:
			app_user.verified = 1
			app_user.save(ignore_permissions=True)
		return app_user, False

	email = placeholder_email(phone)
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": phone,
				"mobile_no": phone,
				"user_type": "Website User",
				"send_welcome_email": 0,
				"roles": [{"role": "Seeker"}],
			}
		).insert(ignore_permissions=True)

	app_user = frappe.get_doc(
		{"doctype": "App User", "phone": phone, "user": email, "verified": 1, "role": "seeker"}
	).insert(ignore_permissions=True)
	return app_user, True


def sync_roles(user: str, app_role: str) -> None:
	"""Every app user is a Seeker; owners and brokers are also Advertisers."""
	doc = frappe.get_doc("User", user)
	wanted = {"Seeker"} | ({"Advertiser"} if app_role in ADVERTISER_ROLES else set())
	missing = wanted - {r.role for r in doc.roles}
	if missing:
		# Runs as the app user (e.g. account.update_profile), who can't edit roles.
		doc.append_roles(*missing)
		doc.flags.ignore_permissions = True
		doc.save()


def issue_token(user: str) -> str:
	"""Return "api_key:api_secret" for `Authorization: token <...>`.

	Reuses the existing pair so logging in on a second device keeps the first
	one signed in; logout rotates the secret.
	"""
	doc = frappe.get_doc("User", user)
	secret = None
	if doc.api_key:
		secret = get_decrypted_password("User", user, "api_secret", raise_exception=False)
	if not doc.api_key or not secret:
		doc.api_key = doc.api_key or frappe.generate_hash(length=15)
		secret = frappe.generate_hash(length=15)
		doc.api_secret = secret
		doc.save(ignore_permissions=True)
	return f"{doc.api_key}:{secret}"


def rotate_secret(user: str) -> None:
	doc = frappe.get_doc("User", user)
	doc.api_secret = frappe.generate_hash(length=15)
	doc.save(ignore_permissions=True)
