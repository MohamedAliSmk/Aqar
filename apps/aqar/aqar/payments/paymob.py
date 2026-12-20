"""Paymob client (Egypt): Intention API + unified checkout, HMAC callbacks, refunds.

Only background jobs call the HTTP functions (create_intention, refund); the
webhook only verifies and reads. The pure parts (payload, HMAC, checkout URL,
callback parsing) are unit-tested.

Docs (checked 2026-12):
- Create intention: POST {base}/v1/intention/ with `Authorization: Token <secret key>`;
  amount in piasters, payment_methods = integration IDs, billing_data needs a phone.
  special_reference comes back in the callback as order.merchant_order_id.
- Checkout: {base}/unifiedcheckout/?publicKey=<public key>&clientSecret=<client_secret>
- Transaction processed callback: POST JSON {"type": "TRANSACTION", "obj": {...}} with
  ?hmac=<hex> = HMAC-SHA512 of 20 fields of obj, concatenated in HMAC_FIELDS order,
  booleans written "true"/"false".
- Refund: POST {base}/api/acceptance/void_refund/refund {transaction_id, amount_cents}.
  GUESS: authenticated with the same `Token <secret key>` header as the intention API
  (the older docs use an auth_token from /api/auth/tokens). Check in Paymob's sandbox.
"""

import hashlib
import hmac as _hmac
from dataclasses import dataclass

import requests

TIMEOUT = 20
HMAC_FIELDS = (
	"amount_cents",
	"created_at",
	"currency",
	"error_occured",
	"has_parent_transaction",
	"id",
	"integration_id",
	"is_3d_secure",
	"is_auth",
	"is_capture",
	"is_refunded",
	"is_standalone_payment",
	"is_voided",
	"order.id",
	"owner",
	"pending",
	"source_data.pan",
	"source_data.sub_type",
	"source_data.type",
	"success",
)


class PaymobError(Exception):
	pass


@dataclass
class Config:
	base_url: str
	secret_key: str
	public_key: str
	hmac_secret: str
	integration_ids: list[int]

	@property
	def ready(self) -> bool:
		return bool(self.secret_key and self.public_key and self.hmac_secret and self.integration_ids)


def parse_integration_ids(value: str | None) -> list[int]:
	out = []
	for part in str(value or "").replace("،", ",").split(","):
		part = part.strip()
		if part.isdigit():
			out.append(int(part))
	return out


def to_cents(amount_egp: float) -> int:
	return round(float(amount_egp) * 100)


# --- HMAC -------------------------------------------------------------------


def _get(obj: dict, dotted: str):
	value = obj
	for key in dotted.split("."):
		if not isinstance(value, dict):
			return None
		value = value.get(key)
	return value


def _text(value) -> str:
	if isinstance(value, bool):
		return "true" if value else "false"
	# GUESS: a missing field (e.g. source_data.pan for a wallet) signs as empty text.
	return "" if value is None else str(value)


def callback_signature(obj: dict, secret: str) -> str:
	message = "".join(_text(_get(obj, f)) for f in HMAC_FIELDS)
	return _hmac.new(secret.encode(), message.encode(), hashlib.sha512).hexdigest()


def verify_callback(obj: dict, received: str | None, secret: str) -> bool:
	if not (received and secret and isinstance(obj, dict)):
		return False
	return _hmac.compare_digest(callback_signature(obj, secret), str(received).strip().lower())


# --- callback ---------------------------------------------------------------


@dataclass
class Transaction:
	id: str
	reference: str | None  # our Payment name (special_reference / merchant_order_id)
	order_id: str | None
	amount_cents: int
	currency: str
	success: bool
	pending: bool
	refunded: bool
	voided: bool
	is_refund: bool  # this transaction is itself a refund of an earlier one

	@property
	def outcome(self) -> str:
		"""paid | failed | refunded | pending"""
		if self.is_refund or self.refunded or self.voided:
			return "refunded" if (self.success or self.refunded or self.voided) else "pending"
		if self.pending:
			return "pending"
		return "paid" if self.success else "failed"


def parse_transaction(obj: dict) -> Transaction:
	order = obj.get("order") if isinstance(obj.get("order"), dict) else {}
	reference = order.get("merchant_order_id") or obj.get("special_reference")
	try:
		cents = int(obj.get("amount_cents") or 0)
	except (TypeError, ValueError):
		cents = 0
	return Transaction(
		id=str(obj.get("id") or ""),
		reference=str(reference) if reference else None,
		order_id=str(order.get("id")) if order.get("id") else None,
		amount_cents=cents,
		currency=str(obj.get("currency") or ""),
		success=obj.get("success") is True,
		pending=obj.get("pending") is True,
		refunded=obj.get("is_refunded") is True,
		voided=obj.get("is_voided") is True,
		is_refund=obj.get("is_refund") is True,
	)


# --- intention + checkout ---------------------------------------------------


def intention_payload(
	*,
	amount_egp: float,
	reference: str,
	integration_ids: list[int],
	item_name: str,
	phone: str,
	first_name: str,
	notification_url: str,
	redirection_url: str,
) -> dict:
	cents = to_cents(amount_egp)
	# Paymob wants these billing keys; "NA" is the documented placeholder.
	billing = {
		"first_name": first_name or "NA",
		"last_name": "NA",
		"phone_number": phone,
		"email": "NA",
		"country": "EG",
		"city": "NA",
		"street": "NA",
		"building": "NA",
		"floor": "NA",
		"apartment": "NA",
	}
	return {
		"amount": cents,
		"currency": "EGP",
		"payment_methods": integration_ids,
		"items": [{"name": item_name[:50], "amount": cents, "quantity": 1}],
		"billing_data": billing,
		"special_reference": reference,
		"notification_url": notification_url,
		"redirection_url": redirection_url,
	}


def checkout_url(base_url: str, public_key: str, client_secret: str) -> str:
	from urllib.parse import urlencode

	return f"{base_url.rstrip('/')}/unifiedcheckout/?" + urlencode(
		{"publicKey": public_key, "clientSecret": client_secret}
	)


def create_intention(cfg: Config, payload: dict) -> dict:
	"""POST the intention. Returns {"id", "client_secret", "checkout_url"}. Jobs only."""
	resp = requests.post(
		f"{cfg.base_url.rstrip('/')}/v1/intention/",
		json=payload,
		headers={"Authorization": f"Token {cfg.secret_key}"},
		timeout=TIMEOUT,
	)
	if resp.status_code >= 400:
		raise PaymobError(f"Paymob intention failed ({resp.status_code}): {resp.text[:500]}")
	data = resp.json()
	secret = data.get("client_secret")
	if not secret:
		raise PaymobError("Paymob intention response had no client_secret")
	return {
		"id": str(data.get("intention_order_id") or data.get("id") or ""),
		"client_secret": secret,
		"checkout_url": checkout_url(cfg.base_url, cfg.public_key, secret),
	}


def refund(cfg: Config, transaction_id: str, amount_cents: int) -> dict:
	"""Refund a paid transaction. Jobs only."""
	resp = requests.post(
		f"{cfg.base_url.rstrip('/')}/api/acceptance/void_refund/refund",
		json={"transaction_id": transaction_id, "amount_cents": amount_cents},
		headers={"Authorization": f"Token {cfg.secret_key}"},
		timeout=TIMEOUT,
	)
	if resp.status_code >= 400:
		raise PaymobError(f"Paymob refund failed ({resp.status_code}): {resp.text[:500]}")
	return resp.json()
