"""Meilisearch: a small HTTP client and the SearchParams -> filter/sort translation.

Meilisearch is our own service (docker-compose), not a third-party API, so
search.units queries it inside the request, with a short timeout and the SQL
fallback (search/db.py) if it doesn't answer. Writes to the index only happen
in background jobs (search/sync.py).

Config lives in site config (docker/frappe-entrypoint.sh sets the first two):
  meilisearch_url    e.g. http://meilisearch:7700
  meilisearch_key    master key or an API key with search + documents rights
  meilisearch_index  optional, defaults to aqar_units_<site>
"""

import hashlib
import json
import re

import frappe
import requests

from aqar.search.params import SearchParams

SEARCH_TIMEOUT = 3
WRITE_TIMEOUT = 30

SETTINGS = {
	"searchableAttributes": ["district", "compound", "city", "governorate", "title"],
	"filterableAttributes": [
		"purposes",
		"rent_price",
		"sale_price",
		"price_min",
		"area_sqm",
		"bedrooms",
		"bathrooms",
		"finishing",
		"furnished",
		"district",
		"city",
		"governorate",
		"compound",
		"property_type",
		"has_owner",
		"_geo",
	],
	"sortableAttributes": ["published_at", "rent_price", "sale_price", "price_min", "has_owner", "_geo"],
	# The user's chosen order wins; free text narrows the results but doesn't reorder them.
	"rankingRules": ["sort", "words", "typo", "proximity", "attribute", "exactness"],
	"pagination": {"maxTotalHits": 5000},
}

# What the results list and the map need; the unit page loads the rest.
CARD_FIELDS = [
	"id",
	"title",
	"district",
	"city",
	"compound",
	"property_type",
	"finishing",
	"floor",
	"area_sqm",
	"bedrooms",
	"bathrooms",
	"purposes",
	"rent_price",
	"sale_price",
	"furnished",
	"has_owner",
	"listings_count",
	"published_at",
	"cover",
	"_geo",
]


class MeiliError(Exception):
	pass


def configured() -> bool:
	return bool(frappe.conf.get("meilisearch_url"))


def index_uid() -> str:
	return frappe.conf.get("meilisearch_index") or "aqar_units_" + re.sub(
		r"[^A-Za-z0-9_-]", "_", frappe.local.site or "site"
	)


def _request(method: str, path: str, *, timeout: float, body=None) -> dict:
	url = frappe.conf.get("meilisearch_url", "").rstrip("/") + path
	headers = {"Content-Type": "application/json"}
	if frappe.conf.get("meilisearch_key"):
		headers["Authorization"] = f"Bearer {frappe.conf.get('meilisearch_key')}"
	try:
		resp = requests.request(method, url, headers=headers, json=body, timeout=timeout)
	except requests.RequestException as e:
		raise MeiliError(f"Meilisearch unreachable: {e}") from e
	if resp.status_code >= 400:
		raise MeiliError(f"Meilisearch {method} {path}: {resp.status_code} {resp.text[:300]}")
	return resp.json() if resp.content else {}


# --- index management (background jobs only) ---------------------------------


def _settings_key() -> str:
	digest = hashlib.sha1(json.dumps(SETTINGS, sort_keys=True).encode()).hexdigest()[:12]
	return f"aqar:meili_settings:{index_uid()}:{digest}"


def ensure_index():
	"""Create the index and apply SETTINGS once per settings version."""
	if frappe.cache.get_value(_settings_key()):
		return
	try:
		_request("GET", f"/indexes/{index_uid()}", timeout=WRITE_TIMEOUT)
	except MeiliError as e:
		if " 404 " not in str(e):
			raise
		_request("POST", "/indexes", timeout=WRITE_TIMEOUT, body={"uid": index_uid(), "primaryKey": "id"})
	_request("PATCH", f"/indexes/{index_uid()}/settings", timeout=WRITE_TIMEOUT, body=SETTINGS)
	frappe.cache.set_value(_settings_key(), 1)


def upsert(docs: list[dict]) -> dict:
	return _request("POST", f"/indexes/{index_uid()}/documents", timeout=WRITE_TIMEOUT, body=docs)


def delete(ids: list[str]) -> dict:
	return _request("POST", f"/indexes/{index_uid()}/documents/delete-batch", timeout=WRITE_TIMEOUT, body=ids)


def delete_all() -> dict:
	return _request("DELETE", f"/indexes/{index_uid()}/documents", timeout=WRITE_TIMEOUT)


def wait_for(task: dict, timeout: float = 10.0):
	"""Wait for an indexing task (reindex and tests only; sync jobs don't wait)."""
	import time

	uid = task.get("taskUid")
	deadline = time.monotonic() + timeout
	while uid is not None and time.monotonic() < deadline:
		state = _request("GET", f"/tasks/{uid}", timeout=WRITE_TIMEOUT)
		if state.get("status") in ("succeeded", "failed", "canceled"):
			if state["status"] != "succeeded":
				raise MeiliError(f"Meilisearch task {uid} {state['status']}: {state.get('error')}")
			return state
		time.sleep(0.05)
	raise MeiliError(f"Meilisearch task {uid} didn't finish in {timeout}s")


# --- search ------------------------------------------------------------------


def quote(value: str) -> str:
	"""A string literal for a Meilisearch filter."""
	return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _num(v: float) -> str:
	return str(int(v)) if float(v).is_integer() else repr(float(v))


def build_filter(p: SearchParams) -> list[str]:
	"""Meilisearch filter expressions (ANDed) for the search."""
	out = []
	if p.purpose:
		out.append(f"purposes = {quote(p.purpose)}")
	if p.districts:
		out.append("district IN [" + ", ".join(quote(d) for d in p.districts) + "]")
	if p.city:
		out.append(f"city = {quote(p.city)}")
	if p.property_type:
		out.append(f"property_type = {quote(p.property_type)}")
	for field, lo, hi in (
		(p.price_field, p.price_min, p.price_max),
		("area_sqm", p.area_min, p.area_max),
		("bedrooms", p.bedrooms_min, p.bedrooms_max),
	):
		if lo is not None:
			out.append(f"{field} >= {_num(lo)}")
		if hi is not None:
			out.append(f"{field} <= {_num(hi)}")
	if p.finishing:
		out.append("finishing IN [" + ", ".join(quote(f) for f in p.finishing) + "]")
	if p.furnished is not None:
		out.append(f"furnished = {'true' if p.furnished else 'false'}")
	if p.bbox:
		south, west, north, east = p.bbox
		out.append(f"_geoBoundingBox([{_num(north)}, {_num(east)}], [{_num(south)}, {_num(west)}])")
	return out


def build_sort(p: SearchParams) -> list[str]:
	"""Requested order, then owner before broker on ties (PRD FR-2)."""
	if p.sort == "cheapest":
		return [f"{p.price_field}:asc", "has_owner:desc", "published_at:desc"]
	if p.sort == "nearest":
		lat, lng = p.near
		return [f"_geoPoint({_num(lat)}, {_num(lng)}):asc", "has_owner:desc", "published_at:desc"]
	return ["published_at:desc", "has_owner:desc"]


def search(p: SearchParams) -> dict:
	"""Run the search; returns {"hits": [docs], "total": n}."""
	body = {
		"q": p.q,
		# Every word must match (default "last" drops words; Arabic "ال" then matches everything).
		"matchingStrategy": "all",
		"filter": build_filter(p),
		"sort": build_sort(p),
		"page": p.page,
		"hitsPerPage": p.page_size,
		"attributesToRetrieve": CARD_FIELDS,
	}
	res = _request("POST", f"/indexes/{index_uid()}/search", timeout=SEARCH_TIMEOUT, body=body)
	return {"hits": res.get("hits", []), "total": res.get("totalHits", 0)}
