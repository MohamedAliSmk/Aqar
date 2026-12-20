"""Listing creation endpoints (PRD FR-1, Phase 2).

Flow in the app:
  1. upload_media() for each photo and the voice note -> upload the file
  2. parse(purpose, text, audio_url) -> draft Listing + background job
  3. parse_status(listing) until "done" (or listen to socket.io `aqar_listing_parse`)
  4. review screen -> publish(listing, data)
"""

import frappe
from frappe import _
from frappe.utils import cint

from aqar import settings
from aqar.api.auth import _require_app_user
from aqar.listings import extraction
from aqar.listings import fields as F
from aqar.media import storage

MAX_TEXT = 4000
MIN_IMAGES = 3
MAX_IMAGES = 20
PARSE_WINDOW_SECONDS = 3600
# Rough box around Egypt; rejects pins dropped in the sea or at (0, 0).
EGYPT_BOUNDS = {"lat": (21.9, 31.8), "lng": (24.6, 37.1)}


class ParseRateLimited(frappe.TooManyRequestsError):
	pass


def _me() -> tuple[str, dict]:
	name = _require_app_user()
	return name, frappe.db.get_value("App User", name, ["role", "user"], as_dict=True)


def _own_draft(listing: str, me: str):
	if not listing or not frappe.db.exists("Listing", listing):
		frappe.throw(_("الإعلان مش موجود."), frappe.DoesNotExistError)
	doc = frappe.get_doc("Listing", listing)
	if doc.advertiser != me:
		frappe.throw(_("الإعلان مش موجود."), frappe.DoesNotExistError)
	return doc


def _check_parse_limit(me: str):
	limit = int(settings.get("parse_per_hour"))
	key = frappe.cache.make_key(f"aqar:parse:{me}")
	count = frappe.cache.incr(key)
	if count == 1:
		frappe.cache.expire(key, PARSE_WINDOW_SECONDS)
	if count > limit:
		minutes = max(1, (frappe.cache.ttl(key) + 59) // 60)
		frappe.throw(_("استخدمت الـ AI كتير. جرّب تاني بعد {0} دقيقة.").format(minutes), exc=ParseRateLimited)


@frappe.whitelist(methods=["POST"])
def upload_media(kind: str, content_type: str, size: int) -> dict:
	"""Where to upload one photo or voice note.

	Returns {"mode": "r2", "upload_url", "method", "headers", "file_url"} when R2 is
	set up, else {"mode": "frappe"}: upload to /api/method/upload_file (is_private=1)
	and use the returned file_url.
	"""
	me, _info = _me()
	types = {"image": storage.IMAGE_TYPES, "audio": storage.AUDIO_TYPES}.get(kind)
	if types is None:
		frappe.throw(_("نوع الملف مش مدعوم."), frappe.ValidationError)
	content_type = (content_type or "").split(";")[0].strip().lower()
	if content_type not in types:
		frappe.throw(_("نوع الملف مش مدعوم."), frappe.ValidationError)
	size = cint(size)
	if size <= 0 or size > storage.MAX_BYTES[kind]:
		frappe.throw(
			_("الملف كبير. أقصى حجم {0} ميجا.").format(storage.MAX_BYTES[kind] // (1024 * 1024)),
			frappe.ValidationError,
		)
	if not storage.r2_configured():
		return {"mode": "frappe"}
	return storage.presign_upload(me, kind, content_type)


@frappe.whitelist(methods=["POST"])
def parse(
	purpose: str | None = None,
	text: str | None = None,
	audio_url: str | None = None,
	listing: str | None = None,
) -> dict:
	"""Start AI extraction from typed text and/or a voice note.

	Pass `listing` to add more text or voice to an existing draft; the AI keeps the
	values it already found unless the new input changes them.
	"""
	me, info = _me()
	text = (text or "").strip()
	if len(text) > MAX_TEXT:
		frappe.throw(_("الكلام طويل. اختصره لـ {0} حرف.").format(MAX_TEXT), frappe.ValidationError)
	if audio_url and not storage.owned_by(audio_url, me, info.user):
		frappe.throw(_("ملف الصوت مش موجود."), frappe.ValidationError)
	if not text and not audio_url:
		frappe.throw(_("سجّل فويس أو اكتب وصف الشقة."), frappe.ValidationError)
	if listing:
		doc = _own_draft(listing, me)
		if doc.status != "draft":
			frappe.throw(_("الإعلان ده اتنشر خلاص."), frappe.ValidationError)
		if doc.parse_status in ("queued", "transcribing", "extracting"):
			frappe.throw(_("لسه بنقرا الإعلان. استنى ثواني."), frappe.ValidationError)
		if purpose:
			doc.purpose = purpose
	else:
		doc = frappe.new_doc("Listing")
		doc.advertiser = me
		doc.status = "draft"
		doc.purpose = purpose
		doc.advertiser_role = info.role if info.role in F.ADVERTISER_ROLES else "owner"

	if doc.purpose not in F.PURPOSES:
		frappe.throw(_("اختار إيجار ولا بيع."), frappe.ValidationError)

	_check_parse_limit(me)
	if text:
		doc.raw_text = "\n".join(filter(None, [doc.raw_text, text]))
	if audio_url:
		doc.audio_file = audio_url
	doc.parse_status = "queued"
	doc.parse_error = None
	doc.flags.ignore_permissions = True
	doc.save() if not doc.is_new() else doc.insert()

	job_id = f"aqar-listing-parse-{doc.name}"
	frappe.enqueue(
		"aqar.listings.jobs.parse_listing",
		queue="default",
		timeout=300,
		job_id=job_id,
		enqueue_after_commit=True,
		listing=doc.name,
		append_text=text or None,
		audio_url=audio_url or None,
	)
	return {"listing": doc.name, "job_id": job_id, "status": "queued"}


def _draft_payload(doc) -> dict:
	draft = frappe.parse_json(doc.ai_json) if doc.ai_json else {}
	draft.pop("_usage", None)
	if draft:
		draft["low_confidence"] = extraction.low_confidence_fields(draft)
	return draft


@frappe.whitelist(methods=["GET"])
def parse_status(listing: str) -> dict:
	"""Progress of the parse job, and the extracted draft once it is done."""
	me, _info = _me()
	doc = _own_draft(listing, me)
	out = {
		"listing": doc.name,
		"status": doc.parse_status or "queued",
		"error": doc.parse_error,
		"purpose": doc.purpose,
		"transcript": doc.transcript or "",
	}
	if doc.parse_status == "done":
		out["draft"] = _draft_payload(doc)
		out["questions"] = frappe.parse_json(doc.follow_up_questions) if doc.follow_up_questions else []
	return out


def _bad(message: str):
	frappe.throw(message, frappe.ValidationError)


def clean_publish_data(data: dict, me: str, frappe_user: str) -> dict:
	"""Validate the reviewed listing. Returns clean values or throws in Arabic."""
	if not isinstance(data, dict):
		_bad(_("البيانات مش صحيحة."))
	out: dict = {}
	for f, allowed in F.ENUM_FIELDS.items():
		v = data.get(f) or None
		if v is not None and v not in allowed:
			_bad(_("قيمة مش صحيحة في {0}.").format(f))
		out[f] = v
	for f in F.TEXT_FIELDS:
		v = data.get(f)
		out[f] = " ".join(str(v).split())[:140] if v not in (None, "") else None
	for f, (lo, hi) in F.NUMBER_FIELDS.items():
		v = data.get(f)
		if v in (None, ""):
			out[f] = None
			continue
		try:
			num = float(v)
		except (TypeError, ValueError):
			_bad(_("رقم مش صحيح في {0}.").format(f))
		if not lo <= num <= hi:
			_bad(_("رقم مش منطقي في {0}.").format(f))
		out[f] = int(num) if f in F.INT_FIELDS else num
	out["furnished"] = bool(data.get("furnished"))
	amenities = data.get("amenities") or []
	if not isinstance(amenities, list) or any(a not in F.AMENITIES for a in amenities):
		_bad(_("المميزات مش صحيحة."))
	out["amenities"] = [a for a in F.AMENITIES if a in amenities]

	missing = extraction.missing_fields(out)
	if missing:
		_bad(_("ناقص بيانات: {0}").format(", ".join(missing)))

	try:
		lat, lng = float(data.get("lat")), float(data.get("lng"))
	except (TypeError, ValueError):
		_bad(_("حدد مكان الشقة على الخريطة."))
	if not (
		EGYPT_BOUNDS["lat"][0] <= lat <= EGYPT_BOUNDS["lat"][1]
		and EGYPT_BOUNDS["lng"][0] <= lng <= EGYPT_BOUNDS["lng"][1]
	):
		_bad(_("المكان اللي على الخريطة مش في مصر."))
	out["lat"], out["lng"] = round(lat, 6), round(lng, 6)

	images = data.get("images") or []
	if not isinstance(images, list) or len(set(images)) != len(images):
		_bad(_("الصور مش صحيحة."))
	if not MIN_IMAGES <= len(images) <= MAX_IMAGES:
		_bad(_("ارفع من {0} لـ {1} صورة.").format(MIN_IMAGES, MAX_IMAGES))
	if not all(storage.owned_by(url, me, frappe_user) for url in images):
		_bad(_("صورة من الصور مش موجودة. ارفعها تاني."))
	out["images"] = images
	cover = cint(data.get("cover_index"))
	out["cover_index"] = cover if 0 <= cover < len(images) else 0

	title = " ".join(str(data.get("title") or "").split())[:140]
	out["title"] = title or auto_title(out)
	out["description"] = str(data.get("description") or "").strip()[:2000]
	return out


PROPERTY_TYPE_AR = {
	"apartment": "شقة",
	"duplex": "دوبلكس",
	"studio": "استوديو",
	"villa": "فيلا",
	"chalet": "شاليه",
}


def auto_title(d: dict) -> str:
	kind = PROPERTY_TYPE_AR.get(d.get("property_type"), "شقة")
	purpose = "للإيجار" if d.get("purpose") == "rent" else "للبيع"
	rooms = f" {d['bedrooms']} غرف" if d.get("bedrooms") else ""
	place = f" في {d['district']}" if d.get("district") else ""
	return f"{kind}{rooms} {purpose}{place}"


@frappe.whitelist(methods=["POST"])
def publish(listing: str, data: dict | str) -> dict:
	"""Save the reviewed draft as a live listing on a new Property Unit.

	Phase 3 adds duplicate detection here (listing.check_duplicates before
	publish, attach_to_unit / manual_review). Until then every listing gets its
	own unit.
	"""
	me, info = _me()
	doc = _own_draft(listing, me)
	if doc.status != "draft":
		frappe.throw(_("الإعلان ده اتنشر خلاص."), frappe.ValidationError)
	d = clean_publish_data(frappe.parse_json(data) if isinstance(data, str) else data, me, info.user)

	unit = frappe.get_doc(
		{
			"doctype": "Property Unit",
			**{f: d[f] for f in F.TEXT_FIELDS},
			"floor": d["floor"],
			"lat": d["lat"],
			"lng": d["lng"],
			"area_sqm": d["area_sqm"],
			"bedrooms": d["bedrooms"],
			"bathrooms": d["bathrooms"],
			"property_type": d["property_type"],
			"finishing": d["finishing"],
			"amenities": frappe.as_json(d["amenities"]),
			"status": "active",
		}
	).insert(ignore_permissions=True)

	doc.update(
		{
			"unit": unit.name,
			"purpose": d["purpose"],
			"advertiser_role": d["advertiser_role"],
			"price_egp": d["price_egp"],
			"payment": d["payment"],
			"deposit_egp": d["deposit_egp"] or 0,
			"furnished": int(d["furnished"]),
			"title": d["title"],
			"description": d["description"],
			"status": "active",
			"dedup_decision": "new_unit",
		}
	)
	doc.set("images", [])
	for i, url in enumerate(d["images"]):
		doc.append("images", {"file_url": url, "sort_order": i, "is_cover": int(i == d["cover_index"])})
	doc.flags.ignore_permissions = True
	doc.save()

	unit.db_set("canonical_listing", doc.name)
	return {"listing": doc.name, "unit": unit.name, "status": doc.status, "expires_on": str(doc.expires_on)}


@frappe.whitelist(methods=["GET"])
def mine() -> list[dict]:
	"""The signed-in advertiser's listings, newest first (drafts included)."""
	me, _info = _me()
	rows = frappe.get_all(
		"Listing",
		filters={"advertiser": me},
		fields=[
			"name",
			"title",
			"status",
			"purpose",
			"price_egp",
			"payment",
			"unit",
			"expires_on",
			"creation",
		],
		order_by="creation desc",
		limit=100,
		ignore_permissions=True,
	)
	covers = dict(
		frappe.get_all(
			"Listing Image",
			filters={
				"parent": ["in", [r.name for r in rows] or [""]],
				"parenttype": "Listing",
				"is_cover": 1,
			},
			fields=["parent", "file_url"],
			as_list=True,
			ignore_permissions=True,
		)
	)
	for r in rows:
		r["cover"] = covers.get(r.name)
		r["district"] = frappe.db.get_value("Property Unit", r.unit, "district") if r.unit else None
		r["creation"] = str(r["creation"])
		r["expires_on"] = str(r["expires_on"]) if r["expires_on"] else None
	return rows
