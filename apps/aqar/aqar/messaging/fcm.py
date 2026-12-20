"""Firebase Cloud Messaging (HTTP v1) client. Call only from background jobs.

Credentials: a Firebase service account JSON in site config `fcm_service_account`,
either the JSON object itself or a path to the file (relative paths are read
from the site folder). Set with:
  bench --site <site> set-config fcm_service_account fcm-service-account.json
docs/MOBILE.md explains where to download it.
"""

import json
import os
import time

import frappe
import requests

SEND_URL = "https://fcm.googleapis.com/v1/projects/{project}/messages:send"
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
TIMEOUT = 15
TOKEN_CACHE_KEY = "aqar:fcm_access_token"
# Matches the channel the app creates on Android (frontend/src/lib/push.ts).
ANDROID_CHANNEL = "default"


class FCMNotConfigured(Exception):
	pass


class TokenGone(Exception):
	"""The device token is dead (app removed, token rotated): forget the device."""


def service_account() -> dict:
	value = frappe.conf.get("fcm_service_account")
	if not value:
		raise FCMNotConfigured("Set fcm_service_account in site config")
	if isinstance(value, dict):
		return value
	path = value if os.path.isabs(value) else frappe.get_site_path(value)
	with open(path) as f:
		return json.load(f)


def access_token(info: dict) -> str:
	"""OAuth token for the FCM API, cached until a minute before it expires."""
	cached = frappe.cache.get_value(TOKEN_CACHE_KEY)
	if cached and cached.get("expires_at", 0) > time.time() + 60:
		return cached["token"]

	import google.auth.transport.requests
	from google.oauth2 import service_account as sa

	creds = sa.Credentials.from_service_account_info(info, scopes=[SCOPE])
	creds.refresh(google.auth.transport.requests.Request())
	expires_at = creds.expiry.timestamp() if creds.expiry else time.time() + 3000
	frappe.cache.set_value(
		TOKEN_CACHE_KEY,
		{"token": creds.token, "expires_at": expires_at},
		expires_in_sec=max(60, int(expires_at - time.time())),
	)
	return creds.token


def message_payload(token: str, title: str, body: str, data: dict | None = None) -> dict:
	"""One notification for one device. FCM data values must be strings."""
	return {
		"message": {
			"token": token,
			"notification": {"title": title, "body": body},
			"data": {str(k): str(v) for k, v in (data or {}).items() if v is not None},
			"android": {"priority": "high", "notification": {"channel_id": ANDROID_CHANNEL}},
			"apns": {"payload": {"aps": {"sound": "default"}}},
		}
	}


def is_token_gone(status: int, body: dict) -> bool:
	"""FCM says UNREGISTERED (404) for removed apps and INVALID_ARGUMENT for bad tokens."""
	if status == 404:
		return True
	error = (body or {}).get("error") or {}
	codes = {d.get("errorCode") for d in error.get("details") or [] if isinstance(d, dict)}
	if "UNREGISTERED" in codes:
		return True
	# INVALID_ARGUMENT is also used for a bad payload; only blame the token when it says so.
	return status == 400 and "registration token" in str(error.get("message", "")).lower()


def send(token: str, title: str, body: str, data: dict | None = None) -> str:
	"""Send one notification. Returns the FCM message name; raises TokenGone or HTTPError."""
	info = service_account()
	resp = requests.post(
		SEND_URL.format(project=info["project_id"]),
		json=message_payload(token, title, body, data),
		headers={"Authorization": f"Bearer {access_token(info)}"},
		timeout=TIMEOUT,
	)
	if resp.ok:
		return resp.json().get("name", "")
	try:
		err = resp.json()
	except ValueError:
		err = {}
	if is_token_gone(resp.status_code, err):
		raise TokenGone(token[:12])
	resp.raise_for_status()
	return ""
