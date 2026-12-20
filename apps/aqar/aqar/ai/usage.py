"""Records every AI provider call as an AI Usage Log row with its cost.

Callers say what the call is for with `context()`; provider modules call
`record()` after each response. Recording never raises: losing a cost row is
better than failing a user's listing.

	with usage.context("listing_parse", "Listing", listing):
		stt.transcribe(...)
		extraction.extract(...)
"""

import contextlib
import contextvars
from dataclasses import dataclass

import frappe
from frappe.utils import add_days, getdate, nowdate

from aqar import settings
from aqar.ai import pricing

FEATURES = ("listing_parse", "search_parse", "dedup_embedding", "eval", "other")


@dataclass(frozen=True)
class Context:
	feature: str = "other"
	reference_doctype: str | None = None
	reference_name: str | None = None


_current: contextvars.ContextVar[Context | None] = contextvars.ContextVar("aqar_ai_usage", default=None)


def current() -> Context:
	return _current.get() or Context()


@contextlib.contextmanager
def context(feature: str, reference_doctype: str | None = None, reference_name: str | None = None):
	token = _current.set(
		Context(feature if feature in FEATURES else "other", reference_doctype, reference_name)
	)
	try:
		yield
	finally:
		_current.reset(token)


def record(
	provider: str,
	model: str | None,
	*,
	input_tokens: int = 0,
	output_tokens: int = 0,
	cache_read_tokens: int = 0,
	cache_write_tokens: int = 0,
	audio_tokens: int = 0,
	audio_seconds: float = 0.0,
) -> str | None:
	"""Insert one AI Usage Log row; returns its name, or None if recording failed."""
	try:
		ctx = current()
		price = pricing.price_for(model)
		usd = (
			pricing.cost_usd(
				price,
				input_tokens=input_tokens or 0,
				output_tokens=output_tokens or 0,
				cache_read_tokens=cache_read_tokens or 0,
				cache_write_tokens=cache_write_tokens or 0,
				audio_tokens=audio_tokens or 0,
			)
			if price
			else 0.0
		)
		egp = usd * pricing.usd_to_egp()
		doc = frappe.get_doc(
			{
				"doctype": "AI Usage Log",
				"feature": ctx.feature,
				"provider": provider,
				"model": model,
				"reference_doctype": ctx.reference_doctype,
				"reference_name": ctx.reference_name,
				"input_tokens": input_tokens or 0,
				"output_tokens": output_tokens or 0,
				"cache_read_tokens": cache_read_tokens or 0,
				"cache_write_tokens": cache_write_tokens or 0,
				"audio_tokens": audio_tokens or 0,
				"audio_seconds": audio_seconds or 0,
				"cost_usd": usd,
				"cost_egp": egp,
				"price_missing": 0 if price else 1,
			}
		)
		doc.insert(ignore_permissions=True)
		if ctx.reference_doctype == "Listing" and ctx.reference_name:
			# Atomic add, so two jobs on one listing can't lose each other's cost.
			frappe.db.sql(
				"UPDATE `tabListing` SET ai_cost_egp = COALESCE(ai_cost_egp, 0) + %s WHERE name = %s",
				(egp, ctx.reference_name),
			)
		return doc.name
	except Exception:  # noqa: BLE001 -- cost tracking must never break the AI job
		frappe.log_error(title=f"AI usage not recorded: {provider} {model}")
		return None


def listing_cost(listing: str) -> float:
	"""Total AI cost (EGP) of one listing, from its usage rows."""
	total = frappe.db.sql(
		"SELECT SUM(cost_egp) FROM `tabAI Usage Log` WHERE reference_doctype = 'Listing' AND reference_name = %s",
		listing,
	)[0][0]
	return float(total or 0)


def listing_cost_stats(day) -> dict:
	"""AI cost of the listings parsed on `day` (by the usage rows' date).

	Returns {"listings": n, "total_egp": x, "avg_egp": y, "max_egp": z, "max_listing": name}.
	"""
	rows = frappe.db.sql(
		"""
		SELECT reference_name AS listing, SUM(cost_egp) AS cost
		FROM `tabAI Usage Log`
		WHERE reference_doctype = 'Listing'
			AND creation >= %(start)s AND creation < %(end)s
		GROUP BY reference_name
		ORDER BY cost DESC
		""",
		{"start": getdate(day), "end": add_days(getdate(day), 1)},
		as_dict=True,
	)
	total = sum(r.cost or 0 for r in rows)
	return {
		"listings": len(rows),
		"total_egp": total,
		"avg_egp": total / len(rows) if rows else 0.0,
		"max_egp": rows[0].cost if rows else 0.0,
		"max_listing": rows[0].listing if rows else None,
	}


def daily_cost_check():
	"""Scheduler (daily): warn the ops team when yesterday's AI cost per listing is over the limit."""
	limit = float(settings.get("ai_cost_alert_egp") or 0)
	if not limit:
		return None
	day = add_days(nowdate(), -1)
	stats = listing_cost_stats(day)
	if not stats["listings"] or stats["avg_egp"] <= limit:
		return None
	subject = (
		f"AI cost per listing on {day}: {stats['avg_egp']:.2f} EGP average "
		f"(limit {limit:.2f}) over {stats['listings']} listings"
	)
	# Error Log feeds Sentry too (frappe.log_error captures when FRAPPE_SENTRY_DSN is set).
	frappe.log_error(title="AI cost over limit", message=f"{subject}\n{frappe.as_json(stats)}")
	for user in _ops_users():
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": user,
				"type": "Alert",
				"subject": subject,
				"email_content": f"Most expensive listing: {stats['max_listing']} ({stats['max_egp']:.2f} EGP).",
				"document_type": "Listing" if stats["max_listing"] else None,
				"document_name": stats["max_listing"],
			}
		).insert(ignore_permissions=True)
	return stats


def _ops_users() -> list[str]:
	return frappe.get_all(
		"Has Role",
		filters={
			"role": ["in", ["Ops Agent", "System Manager"]],
			"parenttype": "User",
			"parent": ["!=", "Administrator"],
		},
		pluck="parent",
		distinct=True,
	) or ["Administrator"]
