"""SMS fallback. No Egyptian SMS gateway is chosen yet, so this is an interface
with a dev-only `log` provider. Add a provider by adding a function to PROVIDERS.
Call only from background jobs.
"""

import frappe


class SMSNotConfigured(Exception):
	pass


def _log_provider(phone: str, text: str) -> str:
	if not frappe.conf.developer_mode:
		raise SMSNotConfigured("The 'log' SMS provider only works in developer mode")
	frappe.logger("aqar.sms").info(f"SMS to {phone}: {text}")
	print(f"[aqar sms] to {phone}: {text}")
	return "logged"


PROVIDERS = {
	"log": _log_provider,
}


def send(phone: str, text: str) -> str:
	provider = frappe.get_cached_doc("App Settings").sms_provider
	if provider not in PROVIDERS:
		raise SMSNotConfigured("Choose an SMS provider in App Settings")
	return PROVIDERS[provider](phone, text)
