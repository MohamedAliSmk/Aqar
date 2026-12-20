"""Turn free Egyptian-Arabic text about an apartment into a listing draft (PRD FR-1).

`extract()` calls Claude, so it runs only inside the parse job. Everything else
here is pure and unit-tested: the JSON schema, normalising the model's answer,
missing fields and follow-up questions.
"""

import json

from aqar.ai import claude
from aqar.listings import fields as F

SYSTEM = """You turn Egyptian real-estate ads into structured data for an apartment listings app in Egypt.

The ad text is written or spoken by an owner or broker, usually in Egyptian colloquial Arabic, sometimes \
mixed with English or Franco-Arabic, and may come from an imperfect speech-to-text transcript.

Rules:
- Extract only what the text states or clearly implies. Use null for anything not mentioned; never invent \
a value to fill a field.
- Numbers: convert Arabic-Indic digits and words to numbers. "15 ألف" = 15000, "مليون ونص" = 1500000, \
"٣ أوض" = 3 bedrooms. "أرضي" = floor 0, "بدروم" = floor -1.
- price_egp is the asking price in Egyptian pounds: monthly rent for rent ads, total price for sale ads.
- payment: rent ads are usually "monthly" (or "yearly" if stated); sale ads are "cash" or "installments".
- deposit_egp is the security deposit (تأمين) for rent, or the down payment (مقدم) for installments.
- finishing: "سوبر لوكس"/"الترا سوبر لوكس" = super_lux, "تشطيب كامل"/"لوكس" = full, "نص تشطيب" = semi, \
"على الطوب"/"محارة" = none.
- governorate/city/district/compound: write them in Arabic as Egyptians usually write them \
(e.g. governorate "القاهرة", city "القاهرة الجديدة", district "التجمع الخامس"). Fill governorate and city \
when a well-known district makes them obvious.
- advertiser_role: "broker" if the text says سمسار/وسيط/مكتب or mentions commission (عمولة), else "owner" \
only if the speaker clearly owns it, else null.
- amenities: only from the allowed list.
- confidence: for every field, 0 to 1 for how sure you are of the value (0 when the value is null).
- title: a short, clean Arabic listing title (max 60 characters), e.g. "شقة 3 غرف للإيجار في التجمع الخامس".
- description: 2 to 4 clean sentences in simple Egyptian Arabic built only from the extracted facts. \
No phone numbers, names, links, emojis or exaggeration."""

_NULLABLE_STR = {"anyOf": [{"type": "string"}, {"type": "null"}]}
_NULLABLE_NUM = {"anyOf": [{"type": "number"}, {"type": "null"}]}
_NULLABLE_INT = {"anyOf": [{"type": "integer"}, {"type": "null"}]}


def _enum(values) -> dict:
	return {"anyOf": [{"type": "string", "enum": list(values)}, {"type": "null"}]}


def schema() -> dict:
	"""JSON schema for structured outputs (FR-1 shape + title/description)."""
	props = {
		**{f: _enum(v) for f, v in F.ENUM_FIELDS.items()},
		**{f: dict(_NULLABLE_STR) for f in F.TEXT_FIELDS},
		**{f: dict(_NULLABLE_INT if f in F.INT_FIELDS else _NULLABLE_NUM) for f in F.NUMBER_FIELDS},
		"furnished": {"anyOf": [{"type": "boolean"}, {"type": "null"}]},
		"amenities": {"type": "array", "items": {"type": "string", "enum": list(F.AMENITIES)}},
		"title": {"type": "string"},
		"description": {"type": "string"},
		"confidence": {
			"type": "object",
			"properties": {f: {"type": "number"} for f in F.CONFIDENCE_FIELDS},
			"required": list(F.CONFIDENCE_FIELDS),
			"additionalProperties": False,
		},
	}
	return {
		"type": "object",
		"properties": props,
		"required": list(props),
		"additionalProperties": False,
	}


def user_prompt(text: str, purpose: str | None, previous: dict | None = None) -> str:
	parts = []
	if purpose:
		parts.append(f"The advertiser chose: {'for rent' if purpose == 'rent' else 'for sale'}.")
	if previous:
		known = {k: v for k, v in previous.items() if k in F.CONFIDENCE_FIELDS and v not in (None, "")}
		parts.append(
			"Values already confirmed from an earlier part of this ad (keep them unless the new text "
			f"changes them): {json.dumps(known, ensure_ascii=False)}"
		)
	parts.append(f"<ad>\n{text.strip()}\n</ad>")
	return "\n\n".join(parts)


def _clean_number(field: str, value):
	if isinstance(value, bool) or not isinstance(value, int | float):
		return None
	lo, hi = F.NUMBER_FIELDS[field]
	if not lo <= value <= hi:
		return None
	return round(value) if field in F.INT_FIELDS else float(value)


def _clean_conf(value) -> float:
	if isinstance(value, bool) or not isinstance(value, int | float):
		return 0.0
	return round(min(1.0, max(0.0, float(value))), 2)


def normalize(raw: dict, purpose: str | None = None, advertiser_role: str | None = None) -> dict:
	"""Coerce a model answer into a safe draft. Never trusts types or ranges.

	`purpose` and `advertiser_role` are what the user chose in the app; they win
	over whatever the model read from the text.
	"""
	raw = raw if isinstance(raw, dict) else {}
	draft: dict = {}
	for f, allowed in F.ENUM_FIELDS.items():
		draft[f] = raw.get(f) if raw.get(f) in allowed else None
	for f in F.TEXT_FIELDS:
		v = raw.get(f)
		draft[f] = " ".join(v.split())[:140] if isinstance(v, str) and v.strip() else None
	for f in F.NUMBER_FIELDS:
		draft[f] = _clean_number(f, raw.get(f))
	draft["furnished"] = raw.get("furnished") if isinstance(raw.get("furnished"), bool) else None
	amenities = raw.get("amenities") if isinstance(raw.get("amenities"), list) else []
	draft["amenities"] = [a for a in F.AMENITIES if a in amenities]
	draft["title"] = (raw.get("title") or "").strip()[:140] if isinstance(raw.get("title"), str) else ""
	draft["description"] = (
		(raw.get("description") or "").strip()[:2000] if isinstance(raw.get("description"), str) else ""
	)

	conf_in = raw.get("confidence") if isinstance(raw.get("confidence"), dict) else {}
	confidence = {
		f: (_clean_conf(conf_in.get(f)) if draft.get(f) is not None else 0.0) for f in F.CONFIDENCE_FIELDS
	}

	if purpose in F.PURPOSES:
		draft["purpose"] = purpose
		confidence["purpose"] = 1.0
	if advertiser_role in F.ADVERTISER_ROLES:
		draft["advertiser_role"] = advertiser_role
		confidence["advertiser_role"] = 1.0
	if draft["purpose"] == "rent" and draft["payment"] is None:
		# Rent in Egypt is monthly unless the text says otherwise.
		draft["payment"] = "monthly"
		confidence["payment"] = 0.5

	draft["confidence"] = confidence
	draft["missing_fields"] = missing_fields(draft)
	return draft


def missing_fields(draft: dict) -> list[str]:
	return [f for f in F.REQUIRED if draft.get(f) in (None, "")]


def low_confidence_fields(draft: dict) -> list[str]:
	conf = draft.get("confidence") or {}
	return [f for f in F.CONFIDENCE_FIELDS if draft.get(f) is not None and conf.get(f, 0) < F.LOW_CONFIDENCE]


def follow_up_questions(draft: dict) -> list[dict]:
	"""At most two questions, for the most important missing fields."""
	missing = set(missing_fields(draft))
	if draft.get("floor") is None:
		missing.add("floor")
	asked = [f for f in F.QUESTIONS if f in missing][: F.MAX_QUESTIONS]
	return [{"field": f, "question": F.QUESTIONS[f]} for f in asked]


def extract(text: str, purpose: str | None, advertiser_role: str | None, previous: dict | None = None):
	"""Call Claude and return (draft, usage). Background jobs only."""
	result = claude.structured(SYSTEM, user_prompt(text, purpose, previous), schema())
	draft = normalize(result.data, purpose, advertiser_role)
	usage = {
		"model": result.model,
		"input_tokens": result.input_tokens,
		"output_tokens": result.output_tokens,
	}
	return draft, usage
