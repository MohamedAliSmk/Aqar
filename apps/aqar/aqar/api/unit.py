"""The unit page (PRD journey 2, screen 4) and contacting an advertiser.

  get(name)                -> specs, gallery, advertisers (owner first), is_favorite
  contact(listing, channel) -> logs a Unit Contact, returns the phone + WhatsApp link

Advertiser phone numbers are only given out by contact(), to signed-in users,
so every contact is logged (who, which listing, call or WhatsApp).
"""

from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import get_url

from aqar import settings
from aqar.api.auth import _require_app_user
from aqar.permissions import app_user_for
from aqar.search import documents
from aqar.utils import limits

CHANNELS = ("call", "whatsapp")
MAX_GALLERY = 30
ROLE_LABEL = {"owner": "المالك", "broker": "سمسار"}


class UnitNotAvailable(frappe.DoesNotExistError):
	pass


def _not_available():
	frappe.throw(_("الشقة دي مش متاحة دلوقتي."), UnitNotAvailable)


def _images(listings: list[str]) -> dict[str, list[str]]:
	rows = frappe.get_all(
		"Listing Image",
		filters={"parent": ["in", listings or [""]], "parenttype": "Listing", "parentfield": "images"},
		fields=["parent", "file_url"],
		order_by="is_cover desc, sort_order asc",
		ignore_permissions=True,
	)
	out: dict[str, list[str]] = {}
	for r in rows:
		out.setdefault(r.parent, []).append(r.file_url)
	return out


def first_name(full_name: str | None) -> str | None:
	"""Only the first name is shown on the unit page (guess: privacy; PRD is silent)."""
	parts = (full_name or "").split()
	return parts[0] if parts else None


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get(name: str) -> dict:
	"""Everything the unit page shows. Advertisers: owner first, then the oldest listing."""
	unit = frappe.db.get_value("Property Unit", name, documents.UNIT_FIELDS, as_dict=True) if name else None
	if not unit or unit.status != "active":
		_not_available()
	listings = frappe.get_all(
		"Listing",
		filters={"unit": unit.name, "status": "active"},
		fields=[
			"name",
			"advertiser",
			"advertiser_role",
			"purpose",
			"price_egp",
			"payment",
			"deposit_egp",
			"furnished",
			"title",
			"description",
			"creation",
		],
		order_by="creation asc",
		ignore_permissions=True,
	)
	if not listings:
		_not_available()
	listings.sort(key=lambda r: (r.advertiser_role != "owner", r.creation))
	canonical = documents.pick_canonical(unit.canonical_listing, listings)
	images = _images([r.name for r in listings])
	names = dict(
		frappe.get_all(
			"App User",
			filters={"name": ["in", list({r.advertiser for r in listings})]},
			fields=["name", "full_name"],
			as_list=True,
			ignore_permissions=True,
		)
	)
	me = app_user_for()

	gallery: list[str] = []
	for listing in [canonical, *[r for r in listings if r.name != canonical.name]]:
		for url in images.get(listing.name, []):
			if url not in gallery:
				gallery.append(url)

	amenities = frappe.parse_json(unit.amenities) if unit.amenities else []
	return {
		"name": unit.name,
		"title": canonical.title or "",
		"description": canonical.description or "",
		**{
			f: unit.get(f)
			for f in (
				"governorate",
				"city",
				"district",
				"compound",
				"floor",
				"property_type",
				"finishing",
				"area_sqm",
				"bedrooms",
				"bathrooms",
				"lat",
				"lng",
			)
		},
		"amenities": amenities or [],
		"purposes": sorted({r.purpose for r in listings}),
		"images": gallery[:MAX_GALLERY],
		"advertisers": [
			{
				"listing": r.name,
				"role": r.advertiser_role,
				"display_name": first_name(names.get(r.advertiser)) or ROLE_LABEL.get(r.advertiser_role),
				"purpose": r.purpose,
				"price_egp": r.price_egp,
				"payment": r.payment,
				"deposit_egp": r.deposit_egp or None,
				"furnished": bool(r.furnished),
				"title": r.title,
				"description": r.description,
				"published_on": str(r.creation.date()),
				"images": images.get(r.name, []),
				"is_mine": bool(me) and r.advertiser == me,
			}
			for r in listings
		],
		"is_favorite": bool(me) and bool(frappe.db.exists("Favorite", {"user": me, "unit": unit.name})),
	}


def whatsapp_url(phone: str, text: str) -> str:
	"""wa.me link with a prefilled message. `phone` is E.164 (+20...)."""
	return f"https://wa.me/{phone.lstrip('+')}?text={quote(text)}"


def contact_message(title: str | None, unit: str) -> str:
	what = f"«{title}»" if title else "الشقة"
	return f"أهلًا، شفت إعلانك {what} وعايز أعرف تفاصيل أكتر.\n{get_url(f'/m/unit/{unit}')}"


@frappe.whitelist(methods=["POST"])
def contact(listing: str, channel: str) -> dict:
	"""Log that the signed-in user is contacting this listing's advertiser; return how to reach them."""
	me = _require_app_user()
	if channel not in CHANNELS:
		frappe.throw(_("اختار اتصال أو واتساب."), frappe.ValidationError)
	row = (
		frappe.db.get_value(
			"Listing", listing, ["name", "unit", "advertiser", "status", "title"], as_dict=True
		)
		if listing
		else None
	)
	if not row or row.status != "active" or not row.unit:
		_not_available()
	if frappe.db.get_value("Property Unit", row.unit, "status") != "active":
		_not_available()
	phone = frappe.db.get_value("App User", row.advertiser, "phone")
	if not phone:
		_not_available()

	if row.advertiser != me:
		limits.hit(
			f"aqar:contact:{me}",
			int(settings.get("contacts_per_hour")),
			_("تواصلت مع معلنين كتير. جرّب تاني بعد {0} دقيقة."),
		)
		frappe.get_doc(
			{
				"doctype": "Unit Contact",
				"listing": row.name,
				"unit": row.unit,
				"user": me,
				"advertiser": row.advertiser,
				"channel": channel,
			}
		).insert(ignore_permissions=True)
	return {
		"phone": phone,
		"tel_url": f"tel:{phone}",
		"whatsapp_url": whatsapp_url(phone, contact_message(row.title, row.unit)),
	}
