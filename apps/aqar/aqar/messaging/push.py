"""Push notifications to the store apps: device registry + a background sender.

The PWA has no push; it keeps realtime updates and WhatsApp. Sending is always
enqueued (CLAUDE.md: no external calls in request handlers).
"""

import frappe
from frappe.utils import now_datetime

from aqar.aqar.doctype.push_device.push_device import device_name
from aqar.messaging import fcm

PLATFORMS = ("android", "ios")
MAX_TOKEN_LENGTH = 4096
# A user rarely has more than a phone or two; stale rows are dropped by FCM errors.
MAX_DEVICES_PER_USER = 10


def register(app_user: str, token: str, platform: str) -> str:
	"""Save (or move) a device token to this user. Returns the Push Device name."""
	name = device_name(token)
	if frappe.db.exists("Push Device", name):
		frappe.db.set_value(
			"Push Device", name, {"user": app_user, "platform": platform, "last_seen": now_datetime()}
		)
	else:
		frappe.get_doc(
			{
				"doctype": "Push Device",
				"user": app_user,
				"platform": platform,
				"token": token,
				"last_seen": now_datetime(),
			}
		).insert(ignore_permissions=True)
	_trim(app_user)
	return name


def _trim(app_user: str):
	old = frappe.get_all(
		"Push Device",
		filters={"user": app_user},
		order_by="last_seen desc",
		pluck="name",
		start=MAX_DEVICES_PER_USER,
		limit=1000,
	)
	for name in old:
		frappe.delete_doc("Push Device", name, ignore_permissions=True, force=True)


def unregister(app_user: str, token: str) -> bool:
	name = device_name(token)
	if frappe.db.get_value("Push Device", name, "user") != app_user:
		return False
	frappe.delete_doc("Push Device", name, ignore_permissions=True, force=True)
	return True


def notify(app_user: str, title: str, body: str, route: str | None = None):
	"""Queue a notification to every device of an App User (no-op if they have none)."""
	if not frappe.db.exists("Push Device", {"user": app_user}):
		return
	frappe.enqueue(
		"aqar.messaging.push.send",
		queue="short",
		enqueue_after_commit=True,
		app_user=app_user,
		title=title,
		body=body,
		route=route,
	)


def send(app_user: str, title: str, body: str, route: str | None = None) -> int:
	"""Background job: send to each device; forget devices FCM says are gone. Returns sent count."""
	devices = frappe.get_all("Push Device", filters={"user": app_user}, fields=["name", "token"])
	data = {"route": route} if route else None
	sent = 0
	for d in devices:
		try:
			fcm.send(d.token, title, body, data)
			sent += 1
		except fcm.FCMNotConfigured:
			frappe.logger("aqar").info(f"push to {app_user}: FCM not configured ({title})")
			return 0
		except fcm.TokenGone:
			frappe.delete_doc("Push Device", d.name, ignore_permissions=True, force=True)
		except Exception:  # noqa: BLE001 -- one bad device must not stop the others
			frappe.log_error(
				title="Push notification failed", reference_doctype="Push Device", reference_name=d.name
			)
	return sent
