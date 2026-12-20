"""Extraction eval: run Claude on tests/fixtures/listings_ar.json, report per-field accuracy.

This calls the real Claude API (costs money; about 12-30 small requests). Run it
when the prompt, schema or model changes:

    bench --site aqar.local execute aqar.listings.eval.run
    bench --site aqar.local execute aqar.listings.eval.run --kwargs "{'limit': 5}"

Only fields listed in each example's `expected` are scored. Text fields match
if either value contains the other (so "التجمع" vs "التجمع الخامس" counts).
"""

import json
import os
from collections import defaultdict

from aqar.ai import usage as ai_usage
from aqar.listings import extraction

FIXTURE = os.path.join(os.path.dirname(__file__), "..", "tests", "fixtures", "listings_ar.json")


def _norm_text(v) -> str:
	return " ".join(str(v).replace("ال", "", 1).split()) if v else ""


def field_matches(field: str, expected, got) -> bool:
	if field in ("governorate", "city", "district", "compound"):
		a, b = _norm_text(expected), _norm_text(got)
		return bool(a and b) and (a in b or b in a)
	if isinstance(expected, int | float) and not isinstance(expected, bool):
		return isinstance(got, int | float) and abs(float(got) - float(expected)) < 0.5
	return expected == got


def score(examples: list[dict], drafts: dict[str, dict]) -> dict:
	"""Pure scoring, unit-tested. drafts maps example id -> normalised draft."""
	hits, totals, misses = defaultdict(int), defaultdict(int), []
	for ex in examples:
		draft = drafts.get(ex["id"])
		for field, expected in ex["expected"].items():
			totals[field] += 1
			got = draft.get(field) if draft else None
			if draft and field_matches(field, expected, got):
				hits[field] += 1
			else:
				misses.append({"id": ex["id"], "field": field, "expected": expected, "got": got})
	per_field = {f: round(hits[f] / totals[f], 3) for f in sorted(totals)}
	overall = round(sum(hits.values()) / max(1, sum(totals.values())), 3)
	return {"overall": overall, "per_field": per_field, "misses": misses}


def run(limit: int | None = None, path: str = FIXTURE) -> dict:
	with open(path, encoding="utf-8") as f:
		examples = json.load(f)["examples"][: limit or None]
	drafts, tokens = {}, {"input": 0, "output": 0}
	for ex in examples:
		try:
			with ai_usage.context("eval"):
				draft, usage = extraction.extract(ex["text"], ex.get("purpose"), None)
			drafts[ex["id"]] = draft
			tokens["input"] += usage["input_tokens"]
			tokens["output"] += usage["output_tokens"]
		except Exception as e:  # noqa: BLE001 -- keep going; a failed example scores 0
			print(f"{ex['id']}: {e}")
	report = {**score(examples, drafts), "examples": len(examples), "tokens": tokens}
	print(json.dumps(report, ensure_ascii=False, indent=2))
	return report
