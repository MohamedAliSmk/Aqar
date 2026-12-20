"""Phone OTP: issue, rate-limit, deliver (in a job) and verify.

State lives in Redis only:
  aqar:otp:<phone>        {"hash": ..., "attempts": n}   expires after otp_ttl_minutes
  aqar:otp_sends:<phone>  send counter                    expires 1 hour after the first send
The code itself is never stored, only an HMAC of it.
"""

import hashlib
import hmac
import secrets

import frappe
from frappe import _
from frappe.utils.password import get_encryption_key

from aqar import settings
from aqar.messaging import sms, whatsapp

CODE_LENGTH = 6
SEND_WINDOW_SECONDS = 3600


class OTPRateLimited(frappe.TooManyRequestsError):
	pass


def _code_key(phone: str) -> str:
	return f"aqar:otp:{phone}"


def _sends_key(phone: str) -> str:
	return frappe.cache.make_key(f"aqar:otp_sends:{phone}")


def _digest(phone: str, code: str) -> str:
	return hmac.new(get_encryption_key().encode(), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def generate_code() -> str:
	return f"{secrets.randbelow(10**CODE_LENGTH):0{CODE_LENGTH}d}"


def sends_in_window(phone: str) -> int:
	return int(frappe.cache.get(_sends_key(phone)) or 0)


def issue(phone: str) -> dict:
	"""Create a code for an already-normalised phone and enqueue its delivery."""
	limit = int(settings.get("otp_sends_per_hour"))
	key = _sends_key(phone)
	count = frappe.cache.incr(key)
	if count == 1:
		frappe.cache.expire(key, SEND_WINDOW_SECONDS)
	if count > limit:
		retry_in = frappe.cache.ttl(key)
		frappe.throw(
			_("طلبت كود كتير. جرّب تاني بعد {0} دقيقة.").format(max(1, (retry_in + 59) // 60)),
			exc=OTPRateLimited,
		)

	code = generate_code()
	ttl = int(settings.get("otp_ttl_minutes")) * 60
	frappe.cache.set_value(
		_code_key(phone), {"hash": _digest(phone, code), "attempts": 0}, expires_in_sec=ttl
	)
	frappe.enqueue(
		"aqar.auth.otp.deliver",
		queue="short",
		enqueue_after_commit=True,
		phone=phone,
		code=code,
	)
	return {"expires_in": ttl, "sends_left": max(0, limit - count)}


def is_review_login(phone: str, code: str) -> bool:
	"""Store reviewers can't receive our WhatsApp code, so Apple and Google get a
	fixed demo login. Off unless site config has
	  "store_review_login": {"phone": "+2010...", "code": "123456"}
	(GUESS: the PRD doesn't cover store review; see docs/MOBILE.md). Use a number
	nobody owns and remove it after review if you like."""
	cfg = frappe.conf.get("store_review_login") or {}
	if not isinstance(cfg, dict) or not cfg.get("phone") or not cfg.get("code"):
		return False
	from aqar.utils.phone import InvalidPhone, normalize_phone

	try:
		review_phone = normalize_phone(cfg["phone"])
	except InvalidPhone:
		return False
	return phone == review_phone and hmac.compare_digest(str(cfg["code"]), code)


def verify(phone: str, code: str) -> bool:
	"""True once for a correct code; the code is then consumed.

	Each wrong try counts; after otp_max_attempts the code is dropped and the
	user must request a new one.
	"""
	if is_review_login(phone, code):
		return True
	key = _code_key(phone)
	state = frappe.cache.get_value(key)
	if not state:
		return False
	if hmac.compare_digest(state["hash"], _digest(phone, code)):
		frappe.cache.delete_value(key)
		return True
	state["attempts"] += 1
	if state["attempts"] >= int(settings.get("otp_max_attempts")):
		frappe.cache.delete_value(key)
	else:
		ttl = frappe.cache.ttl(frappe.cache.make_key(key))
		frappe.cache.set_value(key, state, expires_in_sec=max(ttl, 1))
	return False


def otp_text(code: str) -> str:
	return f"كود الدخول بتاعك: {code}\nمتشاركوش مع حد."


def deliver(phone: str, code: str) -> str:
	"""Background job: WhatsApp first, SMS if WhatsApp fails or isn't set up."""
	try:
		whatsapp.send_otp(phone, code)
		return "whatsapp"
	except whatsapp.WhatsAppNotConfigured:
		pass
	except Exception:
		frappe.log_error(title="OTP WhatsApp delivery failed")
	try:
		sms.send(phone, otp_text(code))
		return "sms"
	except Exception:
		frappe.log_error(title="OTP SMS delivery failed")
	return "failed"
