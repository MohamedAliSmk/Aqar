import os

import frappe

from aqar.pwa import app_identity


def get_context(context):
	"""Boot data for the Vue SPA served at /m (read by frappe-ui's jinjaBootData)."""
	csrf_token = frappe.sessions.get_csrf_token()
	# get_csrf_token may write the session; commit so the token is persisted on GET.
	frappe.db.commit()
	ident = app_identity()
	context.boot = {
		"csrf_token": csrf_token,
		"site_name": frappe.local.site,
		"user": frappe.session.user,
		"app_name": ident["name"],
		"theme_color": ident["theme_color"],
		"sentry": sentry_boot(),
	}
	return context


def sentry_boot() -> dict | None:
	"""Browser Sentry settings, or None when Sentry is off.

	Same switch as Frappe's backend Sentry: FRAPPE_SENTRY_DSN in the environment and
	System Settings > Enable Telemetry. AQAR_SENTRY_FRONTEND_DSN, if set, sends
	browser errors to a separate Sentry project.
	"""
	if not frappe.get_system_settings("enable_telemetry"):
		return None
	dsn = os.getenv("AQAR_SENTRY_FRONTEND_DSN") or os.getenv("FRAPPE_SENTRY_DSN")
	if not dsn:
		return None
	return {
		"dsn": dsn,
		"environment": os.getenv("AQAR_ENVIRONMENT")
		or ("development" if frappe.conf.developer_mode else "production"),
		"release": os.getenv("AQAR_RELEASE") or None,
		"traces_sample_rate": float(os.getenv("AQAR_SENTRY_FRONTEND_TRACES_SAMPLE_RATE") or 0),
	}
