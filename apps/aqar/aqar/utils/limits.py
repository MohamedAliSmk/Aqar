"""A per-key counter in Redis for "N times per hour" limits."""

import frappe
from frappe import _

WINDOW_SECONDS = 3600


class RateLimited(frappe.TooManyRequestsError):
	pass


def hit(key: str, limit: int, message: str | None = None, window: int = WINDOW_SECONDS):
	"""Count one use of `key`; throw RateLimited (with minutes to wait) past `limit` per window."""
	cache_key = frappe.cache.make_key(key)
	count = frappe.cache.incr(cache_key)
	if count == 1:
		frappe.cache.expire(cache_key, window)
	if count > limit:
		minutes = max(1, (frappe.cache.ttl(cache_key) + 59) // 60)
		frappe.throw((message or _("طلبات كتير. جرّب تاني بعد {0} دقيقة.")).format(minutes), exc=RateLimited)


def reset(key: str):
	frappe.cache.delete(frappe.cache.make_key(key))
