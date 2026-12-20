"""System-level endpoints used by the frontend to check the backend is reachable."""

import frappe

import aqar


@frappe.whitelist(allow_guest=True, methods=["GET"])
def ping() -> dict:
	"""Health check. Takes no input; returns app version and the current user."""
	return {
		"ok": True,
		"app": "aqar",
		"version": aqar.__version__,
		"user": frappe.session.user,
	}
