"""Typed access to the App Settings single DocType, with PRD defaults as fallback."""

import frappe

DEFAULTS = {
	"seeker_fee_egp": 150,
	"rent_commission_pct": 50,
	"sla_hours": 48,
	"free_listing_limit": 3,
	"listing_expiry_days": 30,
	"reports_to_hide": 3,
	"dedup_auto_attach_min": 75,
	"dedup_manual_review_min": 45,
	"otp_sends_per_hour": 3,
	"otp_ttl_minutes": 10,
	"otp_max_attempts": 5,
	"parse_per_hour": 20,
	"extraction_model": "claude-opus-5-5",
	"stt_model": "gpt-4o-transcribe",
}


def get(key: str):
	"""A setting's value; falls back to the PRD default when the field is empty or 0."""
	value = frappe.get_cached_doc("App Settings").get(key)
	if not value and key in DEFAULTS:
		return DEFAULTS[key]
	return value
