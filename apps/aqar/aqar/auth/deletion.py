"""Delete an app account from inside the app.

Google Play and the App Store both require in-app account deletion for apps
with sign-up. The PRD doesn't say how, so (GUESS, see docs/MOBILE.md):

- Records the business must keep (payments, دوّرلي requests, deals, contact
  logs) stay, but every link to the person is renamed to an anonymous id: the
  App User is named by phone and the Frappe User by a phone-based email, so
  both are renamed (Frappe updates all links) and their personal fields cleared.
- Their listings are taken down (status removed); favorites, push devices and
  the Contact Frappe made for the User are deleted; unpaid دوّرلي requests are closed.
- A paid دوّرلي request that is still open blocks deletion: money is involved,
  so ops close (and maybe refund) it first.
- The same phone can sign up again later as a brand new account.
"""

import frappe
from frappe import _
from frappe.model.rename_doc import rename_doc

from aqar.auth.users import PLACEHOLDER_EMAIL_DOMAIN
from aqar.dawarly import status as request_status

LIVE_LISTING = ("draft", "review", "active")


class OpenPaidRequest(frappe.ValidationError):
	pass


def delete_account(app_user: str) -> str:
	"""Anonymise `app_user`. Returns the new anonymous App User name."""
	if frappe.db.exists("Search Request", {"seeker": app_user, "status": ["in", request_status.OPEN]}):
		frappe.throw(
			_("عندك طلب دوّرلي مدفوع لسه شغال. كلّمنا نقفله الأول، وبعدها تقدر تمسح حسابك."),
			OpenPaidRequest,
		)

	from aqar.dawarly import service

	for name in frappe.get_all("Search Request", {"seeker": app_user, "status": "new"}, pluck="name"):
		service.set_status(
			frappe.get_doc("Search Request", name), "closed_lost", closed_reason="Account deleted"
		)

	for name in frappe.get_all(
		"Listing", {"advertiser": app_user, "status": ["in", LIVE_LISTING]}, pluck="name"
	):
		doc = frappe.get_doc("Listing", name)
		doc.status = "removed"
		doc.flags.ignore_permissions = True
		doc.save()

	user = frappe.db.get_value("App User", app_user, "user")
	# Frappe makes a Contact (name, phone, email) for every User.
	for doctype, field, value in (
		("Favorite", "user", app_user),
		("Push Device", "user", app_user),
		("Contact", "user", user),
	):
		if not value:
			continue
		for name in frappe.get_all(doctype, {field: value}, pluck="name"):
			frappe.delete_doc(doctype, name, ignore_permissions=True, force=True)
	anon = f"deleted-{frappe.generate_hash(length=12)}"

	rename_doc("App User", app_user, anon, force=True, ignore_permissions=True, show_alert=False)
	frappe.db.set_value(
		"App User",
		anon,
		{"phone": anon, "full_name": "", "verified": 0, "active_listings_count": 0},
		update_modified=True,
	)

	if user and frappe.db.exists("User", user):
		new_user = f"{anon}@{PLACEHOLDER_EMAIL_DOMAIN}"
		rename_doc("User", user, new_user, force=True, ignore_permissions=True, show_alert=False)
		frappe.db.set_value(
			"User",
			new_user,
			{
				"enabled": 0,
				"first_name": "Deleted",
				"last_name": "",
				"full_name": "Deleted",
				"mobile_no": "",
				"phone": "",
				"api_key": None,
			},
		)
		# Dead token: the old api_key is gone and the secret is replaced.
		from frappe.utils.password import set_encrypted_password

		set_encrypted_password("User", new_user, frappe.generate_hash(length=15), "api_secret")
		frappe.sessions.clear_sessions(new_user, force=True)
	return anon
