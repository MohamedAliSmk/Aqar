"""Auto-matching between دوّرلي requests and units (PRD FR-3).

Two directions, both background jobs:
  match_request(request)  when a request is paid: search the units already live
  match_unit(unit)        when a listing goes live: check the open requests

A match becomes a Request Suggestion with status `proposed` and source `auto`.
GUESS: proposed suggestions are only for ops; the seeker sees a suggestion
once ops set it to `sent` (the PRD has the team curate suggestions).

GUESS on the rules: same purpose; the unit's district is one of the request's
districts (if it named any); at least bedrooms_min rooms; price up to
budget_max + BUDGET_SLACK (people negotiate). budget_min is ignored: a cheaper
flat is still a match.
"""

import frappe
from frappe import _

from aqar import settings
from aqar.dawarly import status as S
from aqar.search import documents
from aqar.search import params as P

BUDGET_SLACK = 0.10


def _districts(value) -> list[str]:
	if not value:
		return []
	if isinstance(value, str):
		value = frappe.parse_json(value)
	return [d for d in value if isinstance(d, str) and d.strip()] if isinstance(value, list) else []


def price_cap(budget_max) -> float | None:
	return round(float(budget_max) * (1 + BUDGET_SLACK), 2) if budget_max else None


def search_params(req: dict, limit: int) -> P.SearchParams:
	"""The request as a unit search (the same search the app runs)."""
	return P.clean(
		{
			"purpose": req.get("purpose"),
			"districts": _districts(req.get("districts")),
			"price_max": price_cap(req.get("budget_max")),
			"bedrooms_min": req.get("bedrooms_min") or None,
			"page_size": limit,
			"sort": "newest",
		}
	)


def unit_matches(req: dict, doc: dict) -> bool:
	"""Does a unit search document fit a request? Pure; mirrors search_params()."""
	purpose = req.get("purpose")
	if purpose not in (doc.get("purposes") or []):
		return False
	districts = _districts(req.get("districts"))
	if districts and doc.get("district") not in districts:
		return False
	if req.get("bedrooms_min") and (doc.get("bedrooms") or 0) < int(req["bedrooms_min"]):
		return False
	cap = price_cap(req.get("budget_max"))
	price = doc.get(f"{purpose}_price")
	return not cap or (price is not None and price <= cap)


def _already_suggested(request: str) -> set[str]:
	return set(
		frappe.get_all(
			"Request Suggestion", filters={"request": request}, pluck="unit", ignore_permissions=True
		)
	)


def _propose(request: str, unit: str):
	frappe.get_doc(
		{
			"doctype": "Request Suggestion",
			"request": request,
			"unit": unit,
			"status": "proposed",
			"source": "auto",
		}
	).insert(ignore_permissions=True)


def match_request(request: str) -> list[str]:
	"""Propose live units for a newly paid request. Returns the units proposed."""
	from aqar.api.search import run

	req = frappe.db.get_value(
		"Search Request",
		request,
		["name", "status", "purpose", "districts", "budget_max", "bedrooms_min"],
		as_dict=True,
	)
	if not req or not S.is_open(req.status):
		return []
	limit = int(settings.get("auto_match_limit"))
	try:
		params = search_params(req, limit)
	except P.InvalidSearch:
		frappe.log_error(
			title="دوّرلي request can't be searched",
			reference_doctype="Search Request",
			reference_name=request,
		)
		return []
	seen = _already_suggested(request)
	added = []
	for hit in run(params)["hits"]:
		if hit["id"] not in seen:
			_propose(request, hit["id"])
			added.append(hit["id"])
	if added:
		frappe.get_doc("Search Request", request).add_comment(
			"Info", _("Auto-matching proposed {0} unit(s)").format(len(added))
		)
	return added


def open_requests_exist() -> bool:
	return bool(frappe.db.exists("Search Request", {"status": ["in", S.OPEN]}))


def enqueue_unit_match(unit: str | None):
	"""Queue match_unit once per unit per request, only if some request is open."""
	if not unit or not open_requests_exist():
		return
	queued = frappe.local.flags.setdefault("aqar_unit_match", set())
	if unit in queued:
		return
	queued.add(unit)
	frappe.enqueue(
		"aqar.dawarly.matching.match_unit",
		queue="short",
		enqueue_after_commit=True,
		unit=unit,
	)


def match_unit(unit: str) -> list[str]:
	"""Propose a newly live unit to every open request it fits. Returns the requests."""
	doc = documents.unit_document(unit)
	if not doc:
		return []
	candidates = frappe.get_all(
		"Search Request",
		filters={"status": ["in", S.OPEN], "purpose": ["in", doc["purposes"]]},
		fields=["name", "purpose", "districts", "budget_max", "bedrooms_min"],
		ignore_permissions=True,
	)
	added = []
	for req in candidates:
		if unit_matches(req, doc) and unit not in _already_suggested(req.name):
			_propose(req.name, unit)
			frappe.get_doc("Search Request", req.name).add_comment(
				"Info", _("Auto-matching proposed new unit {0}").format(unit)
			)
			added.append(req.name)
	return added
