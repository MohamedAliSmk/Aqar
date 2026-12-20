"""Row-level permissions for app users (Seeker / Advertiser roles).

Ops Agent and System Manager see everything. An app user sees only rows that
belong to their own App User record. Wired in hooks.py
(permission_query_conditions for lists, has_permission for single docs).
"""

import frappe

STAFF_ROLES = {"System Manager", "Ops Agent", "Administrator"}

# doctype -> SQL expression that yields the owning App User name for a row.
_OWNER_EXPR = {
	"App User": "`tabApp User`.`name`",
	"Listing": "`tabListing`.`advertiser`",
	"Search Request": "`tabSearch Request`.`seeker`",
	"Payment": "`tabPayment`.`user`",
	"Favorite": "`tabFavorite`.`user`",
	"Listing Report": "`tabListing Report`.`reporter`",
	"Request Suggestion": (
		"(select `seeker` from `tabSearch Request` sr where sr.`name` = `tabRequest Suggestion`.`request`)"
	),
}


def is_staff(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(STAFF_ROLES.intersection(frappe.get_roles(user)))


def app_user_for(user: str | None = None) -> str | None:
	"""Name of the App User linked to a Frappe user, or None."""
	user = user or frappe.session.user
	if user in ("Guest", None):
		return None
	return frappe.db.get_value("App User", {"user": user}, "name")


def _query(doctype: str, user: str | None) -> str:
	user = user or frappe.session.user
	if is_staff(user):
		return ""
	me = app_user_for(user)
	if not me:
		return "1=0"
	return f"{_OWNER_EXPR[doctype]} = {frappe.db.escape(me)}"


def _owner_of(doc) -> str | None:
	match doc.doctype:
		case "App User":
			return doc.name
		case "Listing":
			return doc.advertiser
		case "Search Request":
			return doc.seeker
		case "Payment" | "Favorite":
			return doc.user
		case "Listing Report":
			return doc.reporter
		case "Request Suggestion":
			return frappe.db.get_value("Search Request", doc.request, "seeker")
	return None


def has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if is_staff(user):
		return True
	me = app_user_for(user)
	# A new doc being created must also name the current user as its owner.
	return bool(me) and _owner_of(doc) == me


def app_user_query(user=None, doctype=None):
	return _query("App User", user)


def listing_query(user=None, doctype=None):
	return _query("Listing", user)


def search_request_query(user=None, doctype=None):
	return _query("Search Request", user)


def payment_query(user=None, doctype=None):
	return _query("Payment", user)


def favorite_query(user=None, doctype=None):
	return _query("Favorite", user)


def listing_report_query(user=None, doctype=None):
	return _query("Listing Report", user)


def request_suggestion_query(user=None, doctype=None):
	return _query("Request Suggestion", user)
