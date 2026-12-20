"""Unit search (PRD FR-2, Phase 4).

  units(...)            filters + bbox + sort + pages -> unit cards (guests allowed)
  parse_query(text | audio_url) -> {token}; a background job turns the words into filters
  parse_status(token)   -> {status, filters, transcript} once the job is done

Results are units, not listings: each apartment shows once however many
advertisers it has. Meilisearch answers when configured; otherwise (or if it
doesn't answer) the same search runs in SQL.
"""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from aqar import settings
from aqar.media import storage
from aqar.permissions import app_user_for
from aqar.search import db, meili, query_parse
from aqar.search import params as P
from aqar.utils import limits

MAX_TEXT = 500


def card(doc: dict) -> dict:
	"""A search document as the app's result card."""
	out = {k: v for k, v in doc.items() if k not in ("id", "_geo", "_geoDistance", "amenities")}
	out["name"] = doc["id"]
	geo = doc.get("_geo") or {}
	out["lat"], out["lng"] = geo.get("lat"), geo.get("lng")
	if "_geoDistance" in doc:
		out["distance_m"] = doc["_geoDistance"]
	return out


def run(p: P.SearchParams) -> dict:
	"""Search with Meilisearch, falling back to SQL. Returns {"hits", "total", "backend"}."""
	if meili.configured():
		try:
			return {**meili.search(p), "backend": "meilisearch"}
		except meili.MeiliError:
			frappe.log_error(title="Meilisearch search failed; used SQL fallback")
	return {**db.search(p), "backend": "db"}


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
@rate_limit(limit=600, seconds=600)
def units(
	q=None,
	purpose=None,
	districts=None,
	city=None,
	property_type=None,
	price_min=None,
	price_max=None,
	area_min=None,
	area_max=None,
	bedrooms_min=None,
	bedrooms_max=None,
	finishing=None,
	furnished=None,
	bbox=None,
	lat=None,
	lng=None,
	sort=None,
	page=None,
	page_size=None,
) -> dict:
	"""Search active units.

	districts / finishing: list or comma-separated. bbox: "south,west,north,east".
	sort: newest | cheapest | nearest (nearest uses lat/lng, else the bbox centre).
	Price filters use the purpose's price (rent or sale) when purpose is given.
	"""
	data = {k: v for k, v in locals().items()}
	for key in ("districts", "finishing"):
		if isinstance(data[key], str) and data[key].startswith("["):
			data[key] = frappe.parse_json(data[key])
	try:
		p = P.clean(data)
	except P.InvalidSearch as e:
		frappe.throw(str(e), frappe.ValidationError)
	res = run(p)
	return {
		"results": [card(d) for d in res["hits"]],
		"total": res["total"],
		"page": p.page,
		"page_size": p.page_size,
		"pages": -(-res["total"] // p.page_size) if res["total"] else 0,
		"params": p.to_dict(),
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=120, seconds=3600)  # per IP, on top of the per-user limit below
def parse_query(text: str | None = None, audio_url: str | None = None) -> dict:
	"""Start turning a sentence or a voice note into search filters (background job).

	Text works for guests; voice needs a signed-in user (only they can upload).
	Poll parse_status(token), or listen to socket.io `aqar_search_parse` when signed in.
	"""
	text = " ".join(str(text or "").split())
	if len(text) > MAX_TEXT:
		frappe.throw(_("الكلام طويل. اختصره لـ {0} حرف.").format(MAX_TEXT), frappe.ValidationError)
	me = app_user_for()
	if audio_url:
		if not me:
			frappe.throw(_("سجّل الدخول عشان تدوّر بالفويس."), frappe.PermissionError)
		if not storage.owned_by(audio_url, me, frappe.session.user):
			frappe.throw(_("ملف الصوت مش موجود."), frappe.ValidationError)
	if not text and not audio_url:
		frappe.throw(_("اكتب أو قول بتدور على إيه."), frappe.ValidationError)

	who = me or f"ip:{frappe.local.request_ip}"
	limits.hit(
		f"aqar:search_parse:{who}",
		int(settings.get("search_parse_per_hour")),
		_("استخدمت البحث بالكلام كتير. جرّب تاني بعد {0} دقيقة، أو استخدم الفلاتر."),
	)
	token = frappe.generate_hash(length=24)
	query_parse.set_state(token, {"status": "queued", "transcript": ""})
	frappe.enqueue(
		"aqar.search.query_parse.parse_job",
		queue="default",
		timeout=120,
		job_id=f"aqar-search-parse-{token}",
		enqueue_after_commit=True,
		token=token,
		text=text or None,
		audio_url=audio_url or None,
		user=frappe.session.user if me else None,
	)
	return {"token": token, "status": "queued"}


@frappe.whitelist(allow_guest=True, methods=["GET"])
def parse_status(token: str) -> dict:
	"""queued | running | done (with filters) | failed (with error)."""
	state = query_parse.get_state(str(token or "")) if token else None
	if not state:
		frappe.throw(_("الطلب ده خلص وقته. جرّب تاني."), frappe.DoesNotExistError)
	return {"token": token, **state}
