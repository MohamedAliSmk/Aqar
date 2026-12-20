"""The same unit search in SQL, for when Meilisearch isn't set up or doesn't answer.

Slower and with plainer text matching than Meilisearch, but it applies the
same filters and orderings, so the app works in development, in tests and
during a Meilisearch outage. The SQL finds the page of unit names; the cards
come from documents.unit_document(), the same builder the index uses.
"""

import frappe

from aqar.search import documents
from aqar.search.params import SearchParams

# Active listings folded per unit, like documents.build().
_LISTINGS = """
	select l.unit,
		min(case when l.purpose = 'rent' then l.price_egp end) as rent_price,
		min(case when l.purpose = 'sale' then l.price_egp end) as sale_price,
		min(l.price_egp) as price_min,
		max(l.furnished) as furnished,
		max(l.advertiser_role = 'owner') as has_owner,
		max(l.creation) as published_at
	from `tabListing` l
	where l.status = 'active' and ifnull(l.unit, '') != ''
	group by l.unit
"""
TEXT_FIELDS = ("u.district", "u.compound", "u.city", "u.governorate")
MIN_WORD = 2


def _where(p: SearchParams) -> tuple[list[str], dict]:
	where = ["u.status = 'active'"]
	values: dict = {}
	if p.purpose:
		where.append(f"a.{p.purpose}_price is not null")
	if p.districts:
		where.append("u.district in %(districts)s")
		values["districts"] = tuple(p.districts)
	if p.city:
		where.append("u.city = %(city)s")
		values["city"] = p.city
	if p.property_type:
		where.append("u.property_type = %(property_type)s")
		values["property_type"] = p.property_type
	price_col = f"a.{p.price_field}"
	for col, key, lo, hi in (
		(price_col, "price", p.price_min, p.price_max),
		("u.area_sqm", "area", p.area_min, p.area_max),
		("u.bedrooms", "bedrooms", p.bedrooms_min, p.bedrooms_max),
	):
		if lo is not None:
			where.append(f"{col} >= %({key}_min)s")
			values[f"{key}_min"] = lo
		if hi is not None:
			where.append(f"{col} <= %({key}_max)s")
			values[f"{key}_max"] = hi
	if p.finishing:
		where.append("u.finishing in %(finishing)s")
		values["finishing"] = tuple(p.finishing)
	if p.furnished is not None:
		where.append("a.furnished = %(furnished)s")
		values["furnished"] = int(p.furnished)
	if p.bbox:
		where.append("u.lat between %(south)s and %(north)s and u.lng between %(west)s and %(east)s")
		values.update(zip(("south", "west", "north", "east"), p.bbox, strict=True))
	words = [w for w in p.q.split() if len(w) >= MIN_WORD]
	for i, w in enumerate(words[:8]):
		# Every word in some place field, like Meilisearch's matchingStrategy "all".
		values[f"w{i}"] = "%" + w.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
		where.append("(" + " or ".join(f"{f} like %(w{i})s" for f in TEXT_FIELDS) + ")")
	return where, values


def _order(p: SearchParams, values: dict) -> str:
	if p.sort == "cheapest":
		col = f"a.{p.price_field}"
		return f"{col} is null, {col} asc, a.has_owner desc, a.published_at desc"
	if p.sort == "nearest":
		values["near_lat"], values["near_lng"] = p.near
		return (
			"pow(u.lat - %(near_lat)s, 2) + pow((u.lng - %(near_lng)s) * cos(radians(%(near_lat)s)), 2) asc, "
			"a.has_owner desc, a.published_at desc"
		)
	return "a.published_at desc, a.has_owner desc"


def search(p: SearchParams) -> dict:
	where, values = _where(p)
	base = f"from `tabProperty Unit` u join ({_LISTINGS}) a on a.unit = u.name where {' and '.join(where)}"
	total = frappe.db.sql(f"select count(*) {base}", values)[0][0]
	order = _order(p, values)
	values.update({"limit": p.page_size, "offset": p.offset})
	names = frappe.db.sql(
		f"select u.name {base} order by {order} limit %(limit)s offset %(offset)s", values, pluck=True
	)
	hits = [doc for doc in (documents.unit_document(n) for n in names) if doc]
	return {"hits": hits, "total": total}
