"""Payment records and their life: checkout, gateway callback, refund.

  new_payment()        a pending Payment for something (today: a دوّرلي request)
  start_checkout()     test gateway: link to the fake checkout page, right away
                       paymob: queue checkout_job, which asks Paymob for an intention
  apply_callback()     the webhook's verified Paymob transaction -> paid / failed / refunded
  request_refund()     paid -> refund_pending, then refund_job asks the gateway

The test gateway lets the whole flow run without Paymob keys. It only works in
developer mode or with `allow_test_payments` in site config, so a production
site can't be "paid" for free by mistake.

When a payment settles, the thing it pays for is told through on_paid /
on_refunded (see _REFERENCE_HANDLERS).
"""

import frappe
from frappe import _
from frappe.utils import get_url, now_datetime
from frappe.utils.password import get_decrypted_password

from aqar import settings
from aqar.payments import paymob

REALTIME_EVENT = "aqar_payment"
TEST_CHECKOUT_PATH = "/m/pay/test/{name}"

# reference doctype -> (on_paid, on_refunded), dotted paths taking (reference_name, payment doc).
_REFERENCE_HANDLERS = {
	"Search Request": (
		"aqar.dawarly.service.on_paid",
		"aqar.dawarly.service.on_refunded",
	),
}


class PaymentsUnavailable(frappe.ValidationError):
	pass


def gateway() -> str:
	return settings.get("payment_gateway") or "test"


def test_payments_allowed() -> bool:
	return bool(frappe.conf.developer_mode or frappe.conf.allow_test_payments)


def paymob_config() -> paymob.Config:
	s = frappe.get_cached_doc("App Settings")

	def secret(field):
		return get_decrypted_password("App Settings", "App Settings", field, raise_exception=False) or ""

	return paymob.Config(
		base_url=s.paymob_base_url or "https://accept.paymob.com",
		secret_key=secret("paymob_secret_key"),
		public_key=s.paymob_public_key or "",
		hmac_secret=secret("paymob_hmac_secret"),
		integration_ids=paymob.parse_integration_ids(s.paymob_integration_ids),
	)


def ensure_available() -> str:
	"""The gateway to use now; throws an Arabic message if none can take money."""
	gw = gateway()
	if gw == "test" and test_payments_allowed():
		return gw
	if gw == "paymob" and paymob_config().ready:
		return gw
	frappe.log_error(
		title="Payments unavailable",
		message=f"gateway={gw}: set the Paymob keys in App Settings, "
		"or allow test payments (developer mode / allow_test_payments).",
	)
	frappe.throw(_("الدفع مش متاح دلوقتي. جرّب كمان شوية."), exc=PaymentsUnavailable)


def new_payment(user: str, reference_doctype: str, reference_name: str, amount: float):
	gw = ensure_available()
	return frappe.get_doc(
		{
			"doctype": "Payment",
			"user": user,
			"reference_doctype": reference_doctype,
			"reference_name": reference_name,
			"amount": amount,
			"gateway": gw,
			"status": "pending",
		}
	).insert(ignore_permissions=True)


def state(payment) -> dict:
	"""What the app needs to know about a payment."""
	return {
		"name": payment.name,
		"status": payment.status,
		"amount": payment.amount,
		"gateway": payment.gateway,
		"checkout_url": payment.checkout_url if payment.status == "pending" else None,
		"error": bool(payment.error) and payment.status in ("pending", "failed"),
	}


def _publish(payment):
	user = frappe.db.get_value("App User", payment.user, "user")
	if user:
		frappe.publish_realtime(REALTIME_EVENT, state(payment), user=user, after_commit=True)


# --- checkout ---------------------------------------------------------------


def start_checkout(payment, redirect_path: str, item_name: str):
	"""Give the payment a checkout link (test: now; paymob: from a background job)."""
	if payment.gateway == "test":
		payment.db_set("checkout_url", TEST_CHECKOUT_PATH.format(name=payment.name))
		return
	frappe.enqueue(
		"aqar.payments.service.checkout_job",
		queue="short",
		timeout=60,
		enqueue_after_commit=True,
		job_id=f"aqar-checkout-{payment.name}",
		payment=payment.name,
		redirect_path=redirect_path,
		item_name=item_name,
	)


def checkout_job(payment: str, redirect_path: str, item_name: str):
	doc = frappe.get_doc("Payment", payment)
	if doc.status != "pending" or doc.checkout_url:
		return
	user = frappe.db.get_value("App User", doc.user, ["phone", "full_name"], as_dict=True) or {}
	cfg = paymob_config()
	payload = paymob.intention_payload(
		amount_egp=doc.amount,
		reference=doc.name,
		integration_ids=cfg.integration_ids,
		item_name=item_name,
		phone=user.get("phone") or "NA",
		first_name=(user.get("full_name") or "").split(" ")[0],
		notification_url=get_url("/api/method/aqar.api.payment.webhook"),
		redirection_url=get_url(redirect_path),
	)
	try:
		result = paymob.create_intention(cfg, payload)
	except Exception as e:  # noqa: BLE001 -- the app shows a retry; details go to the Error Log
		frappe.log_error(title="Paymob checkout failed", reference_doctype="Payment", reference_name=doc.name)
		doc.db_set({"status": "failed", "error": str(e)[:500]})
		_publish(doc)
		return
	doc.db_set({"gateway_order_id": result["id"], "checkout_url": result["checkout_url"], "error": None})
	_publish(doc)


# --- settling ---------------------------------------------------------------


def _handler(payment, which: int):
	path = _REFERENCE_HANDLERS.get(payment.reference_doctype, (None, None))[which]
	if path and payment.reference_name:
		frappe.get_attr(path)(payment.reference_name, payment)


def mark_paid(payment, gateway_ref: str | None = None, callback: dict | None = None):
	"""pending/failed -> paid, once. A late success after a failed try still counts."""
	if payment.status not in ("pending", "failed"):
		return False
	values = {"status": "paid", "paid_at": now_datetime(), "error": None}
	if gateway_ref:
		values["gateway_ref"] = gateway_ref
	if callback is not None:
		values["callback"] = frappe.as_json(callback, indent=None)
	payment.db_set(values)
	_handler(payment, 0)
	_publish(payment)
	return True


def mark_failed(payment, error: str = "", callback: dict | None = None):
	if payment.status != "pending":
		return False
	values = {"status": "failed", "error": error[:500] or None}
	if callback is not None:
		values["callback"] = frappe.as_json(callback, indent=None)
	payment.db_set(values)
	_publish(payment)
	return True


def mark_refunded(payment, callback: dict | None = None):
	if payment.status not in ("paid", "refund_pending"):
		return False
	values = {"status": "refunded", "refunded_at": now_datetime(), "error": None}
	if callback is not None:
		values["callback"] = frappe.as_json(callback, indent=None)
	payment.db_set(values)
	_handler(payment, 1)
	_publish(payment)
	return True


class CallbackRejected(Exception):
	"""A verified callback that doesn't fit our records (logged, answered 200)."""


def apply_callback(obj: dict) -> str:
	"""Apply a Paymob transaction whose HMAC was already verified. Returns what happened."""
	tx = paymob.parse_transaction(obj)
	name = tx.reference
	if not name or not frappe.db.exists("Payment", name):
		raise CallbackRejected(f"No Payment for reference {name!r}")
	payment = frappe.get_doc("Payment", name, for_update=True)
	if payment.gateway != "paymob":
		raise CallbackRejected(f"Payment {name} isn't a Paymob payment")
	outcome = tx.outcome
	if outcome == "paid":
		if tx.currency != "EGP" or tx.amount_cents != paymob.to_cents(payment.amount):
			raise CallbackRejected(
				f"Payment {name}: paid {tx.amount_cents} {tx.currency}, expected "
				f"{paymob.to_cents(payment.amount)} EGP"
			)
		return "paid" if mark_paid(payment, tx.id, obj) else "duplicate"
	if outcome == "failed":
		return "failed" if mark_failed(payment, "declined", obj) else "ignored"
	if outcome == "refunded":
		return "refunded" if mark_refunded(payment, obj) else "ignored"
	return "pending"


# --- refunds ----------------------------------------------------------------


def request_refund(payment, reason: str = ""):
	"""paid -> refund_pending, then refund_job does the gateway call."""
	if payment.status != "paid":
		frappe.throw(_("Only a paid payment can be refunded (this one is {0})").format(payment.status))
	payment.db_set({"status": "refund_pending", "error": None})
	payment.add_comment("Info", _("Refund requested: {0}").format(reason or "-"))
	frappe.enqueue(
		"aqar.payments.service.refund_job",
		queue="short",
		timeout=60,
		enqueue_after_commit=True,
		job_id=f"aqar-refund-{payment.name}",
		payment=payment.name,
	)


def refund_job(payment: str):
	doc = frappe.get_doc("Payment", payment)
	if doc.status != "refund_pending":
		return
	if doc.gateway == "test":
		mark_refunded(doc)
		return
	try:
		result = paymob.refund(paymob_config(), doc.gateway_ref, paymob.to_cents(doc.amount))
	except Exception as e:  # noqa: BLE001 -- ops see the error on the payment and can retry
		frappe.log_error(title="Paymob refund failed", reference_doctype="Payment", reference_name=doc.name)
		doc.db_set("error", str(e)[:500])
		return
	# Paymob answers with the refund transaction; it may also confirm later by callback.
	if isinstance(result, dict) and result.get("success") is True and not result.get("pending"):
		mark_refunded(doc, result)
