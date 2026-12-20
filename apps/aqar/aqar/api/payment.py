"""Payments: the Paymob webhook, payment status, and the test gateway's fake checkout.

  webhook()                  Paymob "transaction processed" callback (HMAC-checked)
  status(name)               the caller's payment
  test_complete(name, outcome)  the fake checkout page's buttons (test gateway only)

Paymob also sends the shopper back to redirection_url with the result in the
query string; the app ignores that and waits for the webhook, which is the
only thing that marks a payment paid.
"""

import frappe
from frappe import _

from aqar.api.auth import _require_app_user
from aqar.payments import paymob
from aqar.payments import service as payments

TEST_OUTCOMES = ("paid", "failed")


@frappe.whitelist(allow_guest=True, methods=["POST"])
def webhook(**kwargs) -> dict:
	"""Paymob callback. Answers 200 to anything verified, so Paymob stops retrying;
	rejects (401) a bad signature."""
	body = frappe.local.form_dict or {}
	obj = body.get("obj") if isinstance(body.get("obj"), dict) else None
	# A JSON body hides the query string from form_dict, so read ?hmac= from the request.
	request = getattr(frappe.local, "request", None)
	received = (request.args.get("hmac") if request is not None else None) or body.get("hmac")
	secret = payments.paymob_config().hmac_secret
	if obj is None or not paymob.verify_callback(obj, received, secret):
		frappe.local.response.http_status_code = 401
		return {"ok": False}
	if body.get("type") not in (None, "TRANSACTION"):
		return {"ok": True, "result": "ignored"}
	try:
		result = payments.apply_callback(obj)
	except payments.CallbackRejected as e:
		frappe.log_error(title="Paymob callback rejected", message=f"{e}\n\n{frappe.as_json(obj)}")
		result = "rejected"
	return {"ok": True, "result": result}


def _mine(name: str):
	me = _require_app_user()
	doc = frappe.get_doc("Payment", name) if name and frappe.db.exists("Payment", name) else None
	if not doc or doc.user != me:
		frappe.throw(_("الدفع ده مش موجود."), frappe.DoesNotExistError)
	return doc


@frappe.whitelist(methods=["GET"])
def status(name: str) -> dict:
	doc = _mine(name)
	return {
		**payments.state(doc),
		"reference_doctype": doc.reference_doctype,
		"reference_name": doc.reference_name,
	}


@frappe.whitelist(methods=["POST"])
def test_complete(name: str, outcome: str) -> dict:
	"""Settle a test-gateway payment as if the shopper paid or was declined."""
	doc = _mine(name)
	if doc.gateway != "test" or not payments.test_payments_allowed():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if outcome not in TEST_OUTCOMES:
		frappe.throw(_("Unknown outcome"), frappe.ValidationError)
	if outcome == "paid":
		payments.mark_paid(doc, f"test-{frappe.generate_hash(length=10)}")
	else:
		payments.mark_failed(doc, "declined (test)")
	doc.reload()
	return status(name)
