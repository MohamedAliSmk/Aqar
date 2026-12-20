"""Shared helpers for aqar tests."""

import frappe

from aqar.auth.users import get_or_create_app_user


def clear_otp_state(phone: str) -> None:
	frappe.cache.delete_value(f"aqar:otp:{phone}")
	frappe.cache.delete(frappe.cache.make_key(f"aqar:otp_sends:{phone}"))


def make_app_user(phone: str, role: str = "seeker", full_name: str | None = None):
	"""Create (or fetch) an App User + Frappe User the way verify_otp does."""
	app_user, _ = get_or_create_app_user(phone)
	app_user.role = role
	if full_name:
		app_user.full_name = full_name
	app_user.save(ignore_permissions=True)
	return app_user


def make_unit(**kw):
	doc = {
		"doctype": "Property Unit",
		"district": "التجمع الخامس",
		"city": "القاهرة الجديدة",
		"governorate": "القاهرة",
		"bedrooms": 3,
		"area_sqm": 150,
		"lat": 30.0131,
		"lng": 31.4914,
	}
	doc.update(kw)
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_listing(advertiser: str, status: str = "draft", **kw):
	doc = {
		"doctype": "Listing",
		"advertiser": advertiser,
		"advertiser_role": "owner",
		"purpose": "rent",
		"price_egp": 15000,
		"title": "شقة 3 أوض",
		"status": status,
	}
	doc.update(kw)
	return frappe.get_doc(doc).insert(ignore_permissions=True)
