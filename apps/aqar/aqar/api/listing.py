"""Listing creation endpoints (PRD FR-1, Phase 2).

Flow in the app:
  1. upload_media() for each photo and the voice note -> upload the file
  2. parse(purpose, text, audio_url) -> draft Listing + background job
  3. parse_status(listing) until "done" (or listen to socket.io `aqar_listing_parse`)
  4. review screen -> check_duplicates(listing, data)
  5. dedup_status(listing) until "done" (or listen to socket.io `aqar_listing_dedup`)
  6. if a duplicate was found, the app asks "owner or broker?" -> publish(listing, data)
"""

import hashlib
import json

import frappe
from frappe import _
from frappe.utils import add_days, cint, today

from aqar import settings
from aqar.api.auth import _require_app_user
from aqar.dedup import scoring
from aqar.dedup import units as dedup_units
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


class DedupCheckRequired(frappe.ValidationError):
	"""publish() called before check_duplicates finished, or with different data."""


class DuplicateOfOwnListing(frappe.ValidationError):
	"""The advertiser already listed this unit (PRD: block, edit the old listing)."""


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


# Fields that feed the duplicate check. Changing any of them after the check
# means checking again; price, payment, role etc. can still change.
DEDUP_INPUTS = (
	"images",
	"lat",
	"lng",
	"floor",
	"area_sqm",
	"bedrooms",
	"compound",
	"district",
	"city",
	"title",
	"description",
)


def dedup_fingerprint(d: dict) -> str:
	payload = json.dumps({k: d.get(k) for k in DEDUP_INPUTS}, sort_keys=True, ensure_ascii=False)
	return hashlib.sha256(payload.encode()).hexdigest()[:32]


def _set_images(doc, urls: list[str], cover_index: int):
	"""Make the draft's photo rows match `urls`, keeping rows (and their pHash) we already have."""
	existing = {row.file_url: row for row in doc.images}
	rows = []
	for i, url in enumerate(urls):
		row = existing.get(url) or {"file_url": url}
		if isinstance(row, dict):
			row.update({"sort_order": i, "is_cover": int(i == cover_index)})
		else:
			row.sort_order, row.is_cover = i, int(i == cover_index)
		rows.append(row)
	doc.set("images", rows)


@frappe.whitelist(methods=["POST"])
def check_duplicates(listing: str, data: dict | str) -> dict:
	"""Start the duplicate check (background job) for the reviewed draft.

	Poll dedup_status(listing) for the result, then call publish() with the
	same data.
	"""
	me, info = _me()
	doc = _own_draft(listing, me)
	if doc.status != "draft":
		frappe.throw(_("الإعلان ده اتنشر خلاص."), frappe.ValidationError)
	d = clean_publish_data(frappe.parse_json(data) if isinstance(data, str) else data, me, info.user)
	fingerprint = dedup_fingerprint(d)
	job_id = f"aqar-listing-dedup-{doc.name}-{fingerprint[:8]}"
	if doc.dedup_checked_hash == fingerprint and doc.dedup_status in ("queued", "running"):
		return {"listing": doc.name, "job_id": job_id, "status": doc.dedup_status}

	_set_images(doc, d["images"], d["cover_index"])
	doc.update(
		{
			"review_data": frappe.as_json(d),
			"dedup_checked_hash": fingerprint,
			"dedup_status": "queued",
			"dedup_error": None,
			"dedup_result": None,
			"dedup_score": 0,
		}
	)
	doc.flags.ignore_permissions = True
	doc.save()
	frappe.enqueue(
		"aqar.dedup.jobs.check_listing",
		queue="default",
		timeout=300,
		job_id=job_id,
		enqueue_after_commit=True,
		listing=doc.name,
		checked_hash=fingerprint,
	)
	return {"listing": doc.name, "job_id": job_id, "status": "queued"}


def unit_summary(unit: str) -> dict | None:
	"""What the advertiser sees about an existing unit: no other advertiser's details."""
	u = frappe.db.get_value(
		"Property Unit",
		unit,
		["name", "district", "city", "compound", "bedrooms", "area_sqm", "floor", "canonical_listing"],
		as_dict=True,
	)
	if not u:
		return None
	live = frappe.get_all(
		"Listing",
		filters={"unit": unit, "status": "active"},
		pluck="name",
		order_by="creation asc",
		ignore_permissions=True,
	)
	cover_listing = u.canonical_listing or (live[0] if live else None)
	cover = None
	if cover_listing:
		cover = frappe.db.get_value(
			"Listing Image", {"parent": cover_listing, "parenttype": "Listing", "is_cover": 1}, "file_url"
		)
	return {
		"name": u.name,
		"district": u.district,
		"city": u.city,
		"compound": u.compound,
		"bedrooms": u.bedrooms,
		"area_sqm": u.area_sqm,
		"floor": u.floor,
		"cover": cover,
		"listings": len(live),
	}


@frappe.whitelist(methods=["GET"])
def dedup_status(listing: str) -> dict:
	"""Progress of the duplicate check, and its decision once it is done.

	decision: new_unit | attach_to_unit | manual_review | block_same_advertiser
	"""
	me, _info = _me()
	doc = _own_draft(listing, me)
	out = {"listing": doc.name, "status": doc.dedup_status or None, "error": doc.dedup_error}
	if doc.dedup_status == "done" and doc.dedup_result:
		result = frappe.parse_json(doc.dedup_result)
		out["decision"] = result["decision"]
		out["unit"] = unit_summary(result["unit"]) if result.get("unit") else None
		out["own_listing"] = result.get("own_listing")
	return out


def _new_unit(d: dict):
	return frappe.get_doc(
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


def _queue_for_review(doc, result: dict):
	"""One pending Dedup Candidate per unit that scored in the review range or above."""
	review_min = float(settings.get("dedup_manual_review_min"))
	for c in result.get("candidates", []):
		if c["score"] < review_min or c["unit"] == doc.unit:
			continue
		frappe.get_doc(
			{
				"doctype": "Dedup Candidate",
				"listing": doc.name,
				"candidate_unit": c["unit"],
				"score": c["score"],
				"signals": frappe.as_json(c["signals"]),
				"decision": "pending",
			}
		).insert(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def publish(listing: str, data: dict | str) -> dict:
	"""Publish the reviewed draft using the duplicate check's decision.

	- new_unit: a new Property Unit, listing active.
	- attach_to_unit: the listing joins the existing unit as another advertiser.
	- manual_review: a new unit for now, listing "review" until ops merge or keep it.
	- block_same_advertiser: refused; the advertiser should edit their old listing.
	"""
	me, info = _me()
	doc = _own_draft(listing, me)
	if doc.status != "draft":
		frappe.throw(_("الإعلان ده اتنشر خلاص."), frappe.ValidationError)
	d = clean_publish_data(frappe.parse_json(data) if isinstance(data, str) else data, me, info.user)
	if doc.dedup_status != "done" or doc.dedup_checked_hash != dedup_fingerprint(d) or not doc.dedup_result:
		frappe.throw(_("لازم نفحص الإعلان الأول. دوس انشر تاني."), DedupCheckRequired)

	result = frappe.parse_json(doc.dedup_result)
	decision = result["decision"]
	if decision == scoring.BLOCK_SAME_ADVERTISER:
		frappe.throw(
			_("إنت نشرت الشقة دي قبل كده. عدّل إعلانك القديم بدل ما تنزلها تاني."), DuplicateOfOwnListing
		)

	unit = result.get("unit") if decision == scoring.ATTACH_TO_UNIT else None
	if unit and frappe.db.get_value("Property Unit", unit, "status") != "active":
		# The unit was rented/sold since the check: treat this as a new apartment listing.
		unit, decision = None, scoring.NEW_UNIT
	if not unit:
		unit = _new_unit(d).name

	doc.update(
		{
			"unit": unit,
			"purpose": d["purpose"],
			"advertiser_role": d["advertiser_role"],
			"price_egp": d["price_egp"],
			"payment": d["payment"],
			"deposit_egp": d["deposit_egp"] or 0,
			"furnished": int(d["furnished"]),
			"title": d["title"],
			"description": d["description"],
			"status": "review" if decision == scoring.MANUAL_REVIEW else "active",
			"dedup_decision": decision,
		}
	)
	_set_images(doc, d["images"], d["cover_index"])
	doc.flags.ignore_permissions = True
	doc.save()

	if decision == scoring.MANUAL_REVIEW:
		_queue_for_review(doc, result)
	dedup_units.refresh_canonical(unit)
	return {
		"listing": doc.name,
		"unit": unit,
		"status": doc.status,
		"decision": decision,
		"expires_on": str(doc.expires_on) if doc.expires_on else None,
	}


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


STATUS_ACTIONS = ("renew", "stop", "rented")


@frappe.whitelist(methods=["POST"])
def update_status(listing: str, action: str) -> dict:
	"""The advertiser renews, stops, or marks their listing rented/sold (PRD: تجديد / إيقاف / "اتأجرت").

	- renew: active or expired (or stopped) -> active for another listing_expiry_days.
	  Counts toward the free listing limit again when it wasn't live.
	- stop: active or review -> removed (hidden from search; can be renewed later).
	- rented: the apartment is gone. PRD: the unit closes and every listing on it
	  ends at once. Guess: only when the owner says so, or when this is the only
	  live listing on the unit; a broker on a shared unit only ends their own
	  listing, and ops get a note on the unit to confirm, so one broker can't
	  take down everyone else's ads.
	"""
	me, _info = _me()
	doc = _own_draft(listing, me)
	if action not in STATUS_ACTIONS:
		frappe.throw(_("الإجراء مش صحيح."), frappe.ValidationError)
	doc.flags.ignore_permissions = True
	unit_status = frappe.db.get_value("Property Unit", doc.unit, "status") if doc.unit else None

	if action == "renew":
		if doc.status not in ("active", "expired", "removed"):
			frappe.throw(_("الإعلان ده مينفعش يتجدد دلوقتي."), frappe.ValidationError)
		if unit_status != "active":
			frappe.throw(
				_("الشقة دي اتقفلت (اتأجرت أو اتباعت). اعمل إعلان جديد لو رجعت متاحة."),
				frappe.ValidationError,
			)
		doc.status = "active"
		doc.expires_on = add_days(today(), int(settings.get("listing_expiry_days")))
		doc.save()
		return {"listing": doc.name, "status": doc.status, "expires_on": str(doc.expires_on)}

	if action == "stop":
		if doc.status not in ("active", "review"):
			frappe.throw(_("الإعلان ده مش منشور."), frappe.ValidationError)
		doc.status = "removed"
		doc.save()
		return {"listing": doc.name, "status": doc.status}

	# rented / sold
	if doc.status != "active" or unit_status != "active":
		frappe.throw(_("الإعلان ده مش منشور."), frappe.ValidationError)
	others = frappe.db.count(
		"Listing",
		{"unit": doc.unit, "status": ["in", ("active", "review")], "advertiser": ["!=", me]},
	)
	closed_as = "rented" if doc.purpose == "rent" else "sold"
	if doc.advertiser_role == "owner" or not others:
		expired = dedup_units.close_unit(doc.unit, closed_as)
		return {"listing": doc.name, "status": "expired", "unit_closed": True, "expired": expired}
	doc.status = "expired"
	doc.save()
	frappe.get_doc("Property Unit", doc.unit).add_comment(
		"Comment",
		_(
			"سمسار قال إن الشقة {0} (إعلان {1}). باقي الإعلانات لسه شغالة؛ اتأكدوا واقفلوا الوحدة لو صح."
		).format("اتأجرت" if closed_as == "rented" else "اتباعت", doc.name),
	)
	return {"listing": doc.name, "status": doc.status, "unit_closed": False, "expired": [doc.name]}
