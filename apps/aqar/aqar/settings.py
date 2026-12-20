"""Typed access to the App Settings single DocType, with PRD defaults as fallback."""

import frappe

DEFAULTS = {
	"seeker_fee_egp": 150,
	"rent_commission_pct": 50,
	"sla_hours": 48,
	"auto_match_limit": 10,
	"payment_gateway": "test",
	"paymob_base_url": "https://accept.paymob.com",
	"free_listing_limit": 3,
	"listing_expiry_days": 30,
	"reports_to_hide": 3,
	"dedup_auto_attach_min": 75,
	"dedup_manual_review_min": 45,
	"dedup_weight_images": 40,
	"dedup_weight_distance": 20,
	"dedup_weight_floor_area": 15,
	"dedup_weight_description": 15,
	"dedup_weight_identity": 10,
	"dedup_hamming_max": 6,
	"dedup_generic_min_units": 6,
	"embedding_provider": "openai",
	"embedding_model": "text-embedding-3-small",
	"otp_sends_per_hour": 3,
	"otp_ttl_minutes": 10,
	"otp_max_attempts": 5,
	"parse_per_hour": 20,
	"search_parse_per_hour": 30,
	"contacts_per_hour": 30,
	"extraction_model": "claude-opus-5-5",
	"stt_model": "gpt-4o-transcribe",
	"usd_to_egp": 50,
	"ai_cost_alert_egp": 1,
}


def get(key: str):
	"""A setting's value; falls back to the PRD default when the field is empty or 0."""
	value = frappe.get_cached_doc("App Settings").get(key)
	if not value and key in DEFAULTS:
		return DEFAULTS[key]
	return value
