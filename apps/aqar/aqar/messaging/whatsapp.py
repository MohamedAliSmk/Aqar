"""WhatsApp Cloud API client. Call only from background jobs, never in a request."""

import frappe
import requests
from frappe.utils.password import get_decrypted_password

GRAPH_URL = "https://graph.facebook.com/{version}/{phone_number_id}/messages"
GRAPH_VERSION = "v23.0"
TIMEOUT = 15


class WhatsAppNotConfigured(Exception):
	pass


def otp_payload(phone: str, code: str, template: str, language: str) -> dict:
	"""Message body for an authentication template with a copy-code button.

	The code goes both in the body parameter and in the button's URL parameter,
	as Meta requires for authentication templates.
	"""
	return {
		"messaging_product": "whatsapp",
		"to": phone.lstrip("+"),
		"type": "template",
		"template": {
			"name": template,
			"language": {"code": language or "ar"},
			"components": [
				{"type": "body", "parameters": [{"type": "text", "text": code}]},
				{
					"type": "button",
					"sub_type": "url",
					"index": "0",
					"parameters": [{"type": "text", "text": code}],
				},
			],
		},
	}


def send_otp(phone: str, code: str) -> str:
	"""Send the OTP template. Returns the WhatsApp message id; raises on failure."""
	s = frappe.get_cached_doc("App Settings")
	token = get_decrypted_password(
		"App Settings", "App Settings", "whatsapp_access_token", raise_exception=False
	)
	if not (s.whatsapp_phone_number_id and s.whatsapp_otp_template and token):
		raise WhatsAppNotConfigured("Set the WhatsApp fields in App Settings")
	resp = requests.post(
		GRAPH_URL.format(version=GRAPH_VERSION, phone_number_id=s.whatsapp_phone_number_id),
		json=otp_payload(phone, code, s.whatsapp_otp_template, s.whatsapp_template_language),
		headers={"Authorization": f"Bearer {token}"},
		timeout=TIMEOUT,
	)
	resp.raise_for_status()
	return resp.json()["messages"][0]["id"]


def template_payload(phone: str, template: str, language: str, params: list[str]) -> dict:
	"""A plain template message with text parameters in its body."""
	return {
		"messaging_product": "whatsapp",
		"to": phone.lstrip("+"),
		"type": "template",
		"template": {
			"name": template,
			"language": {"code": language or "ar"},
			"components": [
				{"type": "body", "parameters": [{"type": "text", "text": str(p)} for p in params]}
			],
		},
	}


def send_template(phone: str, template: str, params: list[str]) -> str:
	"""Send an approved template. Returns the WhatsApp message id; raises on failure."""
	s = frappe.get_cached_doc("App Settings")
	token = get_decrypted_password(
		"App Settings", "App Settings", "whatsapp_access_token", raise_exception=False
	)
	if not (s.whatsapp_phone_number_id and template and token):
		raise WhatsAppNotConfigured("Set the WhatsApp fields in App Settings")
	resp = requests.post(
		GRAPH_URL.format(version=GRAPH_VERSION, phone_number_id=s.whatsapp_phone_number_id),
		json=template_payload(phone, template, s.whatsapp_template_language, params),
		headers={"Authorization": f"Bearer {token}"},
		timeout=TIMEOUT,
	)
	resp.raise_for_status()
	return resp.json()["messages"][0]["id"]
