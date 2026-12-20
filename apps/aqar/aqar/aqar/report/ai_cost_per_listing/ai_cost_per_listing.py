# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

"""AI cost per listing (PRD target: under 1 EGP), by day, by listing or by feature."""

import frappe
from frappe import _
from frappe.utils import add_days, getdate

from aqar import settings


def execute(filters=None):
	filters = frappe._dict(filters or {})
	start = getdate(filters.from_date or add_days(getdate(), -30))
	end = add_days(getdate(filters.to_date or getdate()), 1)
	group_by = filters.group_by or "Day"
	if group_by == "Listing":
		return by_listing(start, end)
	if group_by == "Feature":
		return by_feature(start, end)
	return by_day(start, end)


def _limit() -> float:
	return float(settings.get("ai_cost_alert_egp") or 0)


def by_day(start, end):
	rows = frappe.db.sql(
		"""
		SELECT DATE(creation) AS day,
			COUNT(DISTINCT CASE WHEN reference_doctype = 'Listing' THEN reference_name END) AS listings,
			SUM(CASE WHEN reference_doctype = 'Listing' THEN cost_egp ELSE 0 END) AS listing_cost,
			SUM(cost_egp) AS total_cost,
			COUNT(*) AS calls
		FROM `tabAI Usage Log`
		WHERE creation >= %(start)s AND creation < %(end)s
		GROUP BY DATE(creation)
		ORDER BY day DESC
		""",
		{"start": start, "end": end},
		as_dict=True,
	)
	limit = _limit()
	for r in rows:
		r.avg_per_listing = (r.listing_cost or 0) / r.listings if r.listings else 0
		r.over_limit = 1 if limit and r.avg_per_listing > limit else 0
	columns = [
		{"fieldname": "day", "label": _("Day"), "fieldtype": "Date", "width": 110},
		{"fieldname": "listings", "label": _("Listings"), "fieldtype": "Int", "width": 90},
		{
			"fieldname": "avg_per_listing",
			"label": _("Avg EGP / Listing"),
			"fieldtype": "Float",
			"precision": 3,
			"width": 140,
		},
		{
			"fieldname": "listing_cost",
			"label": _("Listings Cost (EGP)"),
			"fieldtype": "Float",
			"precision": 2,
			"width": 140,
		},
		{
			"fieldname": "total_cost",
			"label": _("All AI Cost (EGP)"),
			"fieldtype": "Float",
			"precision": 2,
			"width": 130,
		},
		{"fieldname": "calls", "label": _("Calls"), "fieldtype": "Int", "width": 80},
		{"fieldname": "over_limit", "label": _("Over Limit"), "fieldtype": "Check", "width": 90},
	]
	return columns, rows, None, _chart(rows, limit)


def by_listing(start, end):
	rows = frappe.db.sql(
		"""
		SELECT reference_name AS listing, MIN(creation) AS first_call, COUNT(*) AS calls,
			SUM(input_tokens + cache_read_tokens + cache_write_tokens) AS input_tokens,
			SUM(output_tokens) AS output_tokens, SUM(audio_tokens) AS audio_tokens,
			SUM(cost_egp) AS cost
		FROM `tabAI Usage Log`
		WHERE reference_doctype = 'Listing' AND creation >= %(start)s AND creation < %(end)s
		GROUP BY reference_name
		ORDER BY cost DESC
		LIMIT 500
		""",
		{"start": start, "end": end},
		as_dict=True,
	)
	columns = [
		{
			"fieldname": "listing",
			"label": _("Listing"),
			"fieldtype": "Link",
			"options": "Listing",
			"width": 140,
		},
		{"fieldname": "first_call", "label": _("First Call"), "fieldtype": "Datetime", "width": 160},
		{"fieldname": "calls", "label": _("Calls"), "fieldtype": "Int", "width": 70},
		{"fieldname": "input_tokens", "label": _("Input Tokens"), "fieldtype": "Int", "width": 110},
		{"fieldname": "output_tokens", "label": _("Output Tokens"), "fieldtype": "Int", "width": 110},
		{"fieldname": "audio_tokens", "label": _("Audio Tokens"), "fieldtype": "Int", "width": 110},
		{"fieldname": "cost", "label": _("Cost (EGP)"), "fieldtype": "Float", "precision": 3, "width": 110},
	]
	return columns, rows


def by_feature(start, end):
	rows = frappe.db.sql(
		"""
		SELECT feature, model, COUNT(*) AS calls, SUM(cost_usd) AS cost_usd, SUM(cost_egp) AS cost_egp,
			MAX(price_missing) AS price_missing
		FROM `tabAI Usage Log`
		WHERE creation >= %(start)s AND creation < %(end)s
		GROUP BY feature, model
		ORDER BY cost_egp DESC
		""",
		{"start": start, "end": end},
		as_dict=True,
	)
	columns = [
		{"fieldname": "feature", "label": _("Feature"), "fieldtype": "Data", "width": 140},
		{"fieldname": "model", "label": _("Model"), "fieldtype": "Data", "width": 180},
		{"fieldname": "calls", "label": _("Calls"), "fieldtype": "Int", "width": 80},
		{
			"fieldname": "cost_usd",
			"label": _("Cost (USD)"),
			"fieldtype": "Float",
			"precision": 4,
			"width": 110,
		},
		{
			"fieldname": "cost_egp",
			"label": _("Cost (EGP)"),
			"fieldtype": "Float",
			"precision": 2,
			"width": 110,
		},
		{"fieldname": "price_missing", "label": _("No Price"), "fieldtype": "Check", "width": 80},
	]
	return columns, rows


def _chart(rows, limit):
	if not rows:
		return None
	ordered = list(reversed(rows))
	datasets = [{"name": _("Avg EGP / Listing"), "values": [round(r.avg_per_listing, 3) for r in ordered]}]
	if limit:
		datasets.append({"name": _("Limit"), "values": [limit] * len(ordered)})
	return {
		"data": {"labels": [str(r.day) for r in ordered], "datasets": datasets},
		"type": "line",
	}
