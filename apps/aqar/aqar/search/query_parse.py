"""Free Arabic text or a voice note -> search filters (PRD FR-2, search.parse_query).

The API enqueues parse_job(); the job transcribes (if voice), asks Claude for
filters, and leaves the result in the cache under the request's token, where
search.parse_status reads it. Everything except extract() and the job is pure
and unit-tested.
"""

import json

import frappe

from aqar.ai import claude, stt
from aqar.ai import usage as ai_usage
from aqar.listings import fields as F
from aqar.media import storage
from aqar.search import params as P

RESULT_TTL = 600
REALTIME_EVENT = "aqar_search_parse"
FAILED_MESSAGE = "معرفناش نفهم طلبك دلوقتي. جرّب تكتبه تاني أو استخدم الفلاتر."
EMPTY_MESSAGE = "مسمعناش كلام في التسجيل. سجّل تاني أو اكتب اللي بتدور عليه."

SYSTEM = """You turn what a person in Egypt says they are looking for into search filters for an apartment \
listings app.

The request is usually in Egyptian colloquial Arabic, sometimes mixed with English or Franco-Arabic, and may \
come from an imperfect speech-to-text transcript.

Rules:
- Fill only what the request states or clearly implies; use null (or an empty list) for everything else.
- purpose: "rent" for إيجار/أأجر/للإيجار, "sale" for شراء/أشتري/تمليك/للبيع.
- Numbers: convert Arabic-Indic digits and words. "15 ألف" = 15000, "مليون ونص" = 1500000.
- "تحت 15 ألف"/"لحد 15 ألف"/"ميزانيتي 15 ألف" = price_max 15000. "من 10 لـ 15 ألف" = price_min 10000 and \
price_max 15000. "فوق" = price_min. Rent prices are monthly.
- bedrooms: "3 أوض" = bedrooms_min 3 and bedrooms_max 3. "3 أوض أو أكتر"/"على الأقل 3" = bedrooms_min 3 only.
- area: "150 متر" = area_min 135 and area_max 165 (about ±10%) unless the person says "على الأقل" or "أكتر من".
- districts: each area/district/compound named, in Arabic as Egyptians usually write it \
(e.g. "التجمع الخامس", "مدينة نصر", "الشيخ زايد"). "التجمع" alone = "التجمع الخامس".
- city: only if the person names a city without a district.
- finishing: "سوبر لوكس" = super_lux, "متشطبة"/"تشطيب كامل"/"لوكس" = full, "نص تشطيب" = semi, \
"على الطوب" = none.
- furnished: true for مفروشة, false for فاضية/من غير فرش, else null.
- property_type: only if named (شقة = apartment, دوبلكس = duplex, استوديو = studio, فيلا = villa, شاليه = chalet).
- summary: one short Arabic line restating the request, e.g. "شقة 3 أوض للإيجار في التجمع الخامس تحت 15 ألف"."""

_NULLABLE_NUM = {"anyOf": [{"type": "number"}, {"type": "null"}]}
_NULLABLE_INT = {"anyOf": [{"type": "integer"}, {"type": "null"}]}


def _enum(values) -> dict:
	return {"anyOf": [{"type": "string", "enum": list(values)}, {"type": "null"}]}


def schema() -> dict:
	props = {
		"purpose": _enum(F.PURPOSES),
		"property_type": _enum(F.PROPERTY_TYPES),
		"districts": {"type": "array", "items": {"type": "string"}},
		"city": {"anyOf": [{"type": "string"}, {"type": "null"}]},
		"price_min": dict(_NULLABLE_NUM),
		"price_max": dict(_NULLABLE_NUM),
		"area_min": dict(_NULLABLE_NUM),
		"area_max": dict(_NULLABLE_NUM),
		"bedrooms_min": dict(_NULLABLE_INT),
		"bedrooms_max": dict(_NULLABLE_INT),
		"finishing": {"type": "array", "items": {"type": "string", "enum": list(F.FINISHINGS)}},
		"furnished": {"anyOf": [{"type": "boolean"}, {"type": "null"}]},
		"summary": {"type": "string"},
	}
	return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def user_prompt(text: str) -> str:
	return f"<request>\n{text.strip()}\n</request>"


def normalize(raw: dict) -> dict:
	"""Coerce the model's answer into filters that SearchParams accepts. Drops anything invalid."""
	raw = raw if isinstance(raw, dict) else {}
	out: dict = {}
	if raw.get("purpose") in F.PURPOSES:
		out["purpose"] = raw["purpose"]
	if raw.get("property_type") in F.PROPERTY_TYPES:
		out["property_type"] = raw["property_type"]
	districts = raw.get("districts") if isinstance(raw.get("districts"), list) else []
	districts = [" ".join(d.split())[:140] for d in districts if isinstance(d, str) and d.strip()]
	if districts:
		out["districts"] = list(dict.fromkeys(districts))[: P.MAX_DISTRICTS]
	if isinstance(raw.get("city"), str) and raw["city"].strip():
		out["city"] = " ".join(raw["city"].split())[:140]

	limits = {
		"price": (0, F.NUMBER_FIELDS["price_egp"][1], False),
		"area": (0, F.NUMBER_FIELDS["area_sqm"][1], False),
		"bedrooms": (0, F.NUMBER_FIELDS["bedrooms"][1], True),
	}
	for key, (lo, hi, as_int) in limits.items():
		values = {}
		for end in ("min", "max"):
			v = raw.get(f"{key}_{end}")
			if isinstance(v, bool) or not isinstance(v, int | float) or not lo <= v <= hi:
				continue
			values[end] = round(v) if as_int else float(v)
		if "min" in values and "max" in values and values["min"] > values["max"]:
			values["min"], values["max"] = values["max"], values["min"]
		for end, v in values.items():
			out[f"{key}_{end}"] = v

	finishing = raw.get("finishing") if isinstance(raw.get("finishing"), list) else []
	finishing = [f for f in F.FINISHINGS if f in finishing]
	if finishing:
		out["finishing"] = finishing
	if isinstance(raw.get("furnished"), bool):
		out["furnished"] = raw["furnished"]
	summary = raw.get("summary")
	if isinstance(summary, str) and summary.strip():
		out["summary"] = " ".join(summary.split())[:200]
	return out


def extract(text: str) -> tuple[dict, dict]:
	"""Call Claude. Background jobs only."""
	result = claude.structured(SYSTEM, user_prompt(text), schema(), max_tokens=1000)
	usage = {
		"model": result.model,
		"input_tokens": result.input_tokens,
		"output_tokens": result.output_tokens,
	}
	return normalize(result.data), usage


# --- job + cache --------------------------------------------------------------


def cache_key(token: str) -> str:
	return f"aqar:search_parse:{token}"


def set_state(token: str, state: dict, user: str | None = None):
	frappe.cache.set_value(cache_key(token), state, expires_in_sec=RESULT_TTL)
	if user and user != "Guest":
		frappe.publish_realtime(REALTIME_EVENT, {"token": token, **state}, user=user)


def get_state(token: str) -> dict | None:
	# expires=True: keyed values with a TTL must not be memoised in frappe.local.
	return frappe.cache.get_value(cache_key(token), expires=True)


def parse_job(token: str, text: str | None = None, audio_url: str | None = None, user: str | None = None):
	with ai_usage.context("search_parse"):
		_parse_job(token, text, audio_url, user)


def _parse_job(token: str, text: str | None, audio_url: str | None, user: str | None):
	state = {"status": "running", "transcript": ""}
	set_state(token, state, user)
	try:
		heard = ""
		if audio_url:
			audio, filename, content_type = storage.read_bytes(audio_url)
			heard = stt.transcribe(audio, filename, content_type).strip()
			state["transcript"] = heard
		full = "\n".join(filter(None, [(text or "").strip(), heard]))
		if not full:
			set_state(token, {**state, "status": "failed", "error": EMPTY_MESSAGE}, user)
			return
		filters, usage = extract(full)
		frappe.logger("aqar").info(f"search parse usage: {json.dumps(usage)}")
		set_state(token, {**state, "status": "done", "filters": filters, "text": full}, user)
	except Exception:  # noqa: BLE001 -- the user gets a message; the details go to the Error Log
		frappe.log_error(title="Search query parse failed")
		set_state(token, {**state, "status": "failed", "error": FAILED_MESSAGE}, user)
