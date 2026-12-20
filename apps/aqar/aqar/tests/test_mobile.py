"""Phase 7 (store apps): push device API, FCM client, push sender, دوّرلي push and
in-app account deletion."""

import json
import os
import tempfile
from unittest.mock import MagicMock, patch

import frappe
import requests

from aqar.api import account as account_api
from aqar.api import device as device_api
from aqar.auth import deletion
from aqar.auth.users import get_or_create_app_user, issue_token
from aqar.dawarly import notify
from aqar.messaging import fcm, push
from aqar.tests.search_fixtures import SearchTestCase
from aqar.tests.test_dawarly import DawarlyTestCase

TOKEN = "fcm-token-" + "a" * 150
SERVICE_ACCOUNT = {"project_id": "aqar-test", "client_email": "x@aqar-test.iam.gserviceaccount.com"}


def response(status: int, body: dict | None = None):
	r = MagicMock()
	r.status_code = status
	r.ok = 200 <= status < 300
	r.json.return_value = body or {}
	if not r.ok:
		r.raise_for_status.side_effect = requests.HTTPError(f"HTTP {status}")
	return r


class MobileTestCase(SearchTestCase):
	def setUp(self):
		super().setUp()
		self.me = self.user("owner", "منى")
		for key in ("rl:aqar.api.device.register",):
			frappe.cache.delete_keys(key)

	def as_me(self, who=None):
		frappe.set_user((who or self.me).user)

	def devices(self, who=None):
		return frappe.get_all("Push Device", {"user": (who or self.me).name}, pluck="token")


class TestDeviceApi(MobileTestCase):
	def test_register_and_unregister(self):
		self.as_me()
		self.assertEqual(device_api.register(TOKEN, "android"), {"ok": True})
		self.assertEqual(self.devices(), [TOKEN])
		# Registering again (every app start) keeps one row.
		device_api.register(TOKEN, "android")
		self.assertEqual(len(self.devices()), 1)
		self.assertEqual(device_api.unregister(TOKEN), {"ok": True})
		self.assertEqual(self.devices(), [])

	def test_token_moves_to_the_new_login(self):
		other = self.user("seeker")
		self.as_me()
		device_api.register(TOKEN, "ios")
		self.as_me(other)
		device_api.register(TOKEN, "ios")
		self.assertEqual(self.devices(), [])
		self.assertEqual(self.devices(other), [TOKEN])
		# The old owner can't unregister someone else's device.
		self.as_me()
		self.assertEqual(device_api.unregister(TOKEN), {"ok": False})
		self.assertEqual(self.devices(other), [TOKEN])

	def test_validation(self):
		self.as_me()
		for token, platform in (
			("", "android"),
			("has space", "android"),
			("x" * 5000, "ios"),
			(TOKEN, "web"),
		):
			with self.assertRaises(frappe.ValidationError):
				device_api.register(token, platform)

	def test_needs_login(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			device_api.register(TOKEN, "android")

	def test_keeps_latest_devices_only(self):
		with patch.object(push, "MAX_DEVICES_PER_USER", 2):
			for i in range(4):
				push.register(self.me.name, f"tok-{i}", "android")
				frappe.db.set_value(
					"Push Device",
					push.device_name(f"tok-{i}"),
					"last_seen",
					f"2026-12-0{i + 1} 10:00:00",
				)
			push.register(self.me.name, "tok-9", "android")
		self.assertEqual(set(self.devices()), {"tok-9", "tok-3"})


class TestStoreReviewLogin(MobileTestCase):
	def test_fixed_code_only_for_the_review_phone(self):
		from aqar.auth import otp

		cfg = {"store_review_login": {"phone": "01009999999", "code": "246810"}}
		with patch.dict(frappe.local.conf, cfg):
			self.assertTrue(otp.verify("+201009999999", "246810"))
			self.assertTrue(otp.verify("+201009999999", "246810"))  # not used up
			self.assertFalse(otp.verify("+201009999999", "000000"))
			self.assertFalse(otp.verify("+201001111111", "246810"))
		self.assertFalse(otp.verify("+201009999999", "246810"))  # off without config
		with patch.dict(frappe.local.conf, {"store_review_login": {"phone": "bad", "code": "1"}}):
			self.assertFalse(otp.verify("+201009999999", "1"))


class TestFCM(MobileTestCase):
	def test_payload(self):
		p = fcm.message_payload("t", "عنوان", "نص", {"route": "/requests/R-1", "n": 3, "skip": None})
		m = p["message"]
		self.assertEqual(m["token"], "t")
		self.assertEqual(m["notification"], {"title": "عنوان", "body": "نص"})
		self.assertEqual(m["data"], {"route": "/requests/R-1", "n": "3"})
		self.assertEqual(m["android"]["notification"]["channel_id"], "default")

	def test_token_gone(self):
		self.assertTrue(fcm.is_token_gone(404, {}))
		unregistered = {"error": {"details": [{"errorCode": "UNREGISTERED"}]}}
		self.assertTrue(fcm.is_token_gone(400, unregistered))
		self.assertTrue(
			fcm.is_token_gone(
				400, {"error": {"message": "The registration token is not a valid FCM registration token"}}
			)
		)
		self.assertFalse(fcm.is_token_gone(400, {"error": {"message": "Invalid JSON payload"}}))
		self.assertFalse(fcm.is_token_gone(500, {}))

	def test_service_account_from_config(self):
		with (
			patch.dict(frappe.local.conf, {"fcm_service_account": None}),
			self.assertRaises(fcm.FCMNotConfigured),
		):
			fcm.service_account()
		with patch.dict(frappe.local.conf, {"fcm_service_account": SERVICE_ACCOUNT}):
			self.assertEqual(fcm.service_account()["project_id"], "aqar-test")
		with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
			json.dump(SERVICE_ACCOUNT, f)
		self.addCleanup(os.unlink, f.name)
		with patch.dict(frappe.local.conf, {"fcm_service_account": f.name}):
			self.assertEqual(fcm.service_account()["project_id"], "aqar-test")

	def test_send(self):
		with (
			patch.dict(frappe.local.conf, {"fcm_service_account": SERVICE_ACCOUNT}),
			patch.object(fcm, "access_token", return_value="oauth"),
			patch.object(
				fcm.requests, "post", return_value=response(200, {"name": "projects/x/messages/1"})
			) as post,
		):
			self.assertEqual(fcm.send("tok", "t", "b"), "projects/x/messages/1")
			self.assertIn("/projects/aqar-test/messages:send", post.call_args.args[0])
			self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer oauth")
			post.return_value = response(404, {"error": {"status": "NOT_FOUND"}})
			with self.assertRaises(fcm.TokenGone):
				fcm.send("tok", "t", "b")
			post.return_value = response(500)
			with self.assertRaises(requests.HTTPError):
				fcm.send("tok", "t", "b")

	def test_access_token_is_cached(self):
		frappe.cache.set_value(fcm.TOKEN_CACHE_KEY, {"token": "cached", "expires_at": 4102444800})
		self.addCleanup(frappe.cache.delete_value, fcm.TOKEN_CACHE_KEY)
		self.assertEqual(fcm.access_token(SERVICE_ACCOUNT), "cached")


class TestPushSender(MobileTestCase):
	def test_sends_to_every_device_and_drops_dead_ones(self):
		push.register(self.me.name, "good", "android")
		push.register(self.me.name, "dead", "ios")

		def fake_send(token, title, body, data):
			self.assertEqual(data, {"route": "/requests/R-1"})
			if token == "dead":
				raise fcm.TokenGone(token)
			return "ok"

		with patch.object(fcm, "send", side_effect=fake_send):
			self.assertEqual(push.send(self.me.name, "t", "b", route="/requests/R-1"), 1)
		self.assertEqual(self.devices(), ["good"])

	def test_not_configured_is_quiet(self):
		push.register(self.me.name, "good", "android")
		with patch.object(fcm, "send", side_effect=fcm.FCMNotConfigured()):
			self.assertEqual(push.send(self.me.name, "t", "b"), 0)
		self.assertEqual(self.devices(), ["good"])

	def test_notify_enqueues_only_with_devices(self):
		def calls():
			return [c for c in self.enqueue.call_args_list if c.args[:1] == ("aqar.messaging.push.send",)]

		push.notify(self.me.name, "t", "b")
		self.assertEqual(calls(), [])
		push.register(self.me.name, "good", "android")
		push.notify(self.me.name, "t", "b", route="/x")
		self.assertEqual(len(calls()), 1)
		self.assertEqual(calls()[0].kwargs["route"], "/x")


class TestDawarlyPush(DawarlyTestCase):
	def test_notify_send_pushes_with_route(self):
		req = self.paid_request()
		with patch.object(push, "send", return_value=1) as send:
			notify.send(req.name, "paid")
		args, kwargs = send.call_args
		self.assertEqual(args[0], self.seeker.name)
		self.assertEqual(args[1], "وصلنا طلبك")
		self.assertIn("48", args[2])
		self.assertEqual(kwargs["route"], f"/requests/{req.name}")

	def test_push_failure_does_not_stop_whatsapp(self):
		req = self.paid_request()
		self.settings({"whatsapp_request_paid_template": "paid_tpl"})
		with (
			patch.object(push, "send", side_effect=RuntimeError("boom")),
			patch.object(notify.whatsapp, "send_template", return_value="wamid.1"),
		):
			self.assertEqual(notify.send(req.name, "paid"), "wamid.1")

	def test_push_text(self):
		self.assertEqual(
			notify.push_text("suggestion", ["شقة 3 أوض", "link"]), ("ترشيح جديد لطلبك", "شقة 3 أوض")
		)
		self.assertIn("150", notify.push_text("refunded", ["150 ج.م"])[1])
		with self.assertRaises(ValueError):
			notify.push_text("nope", [])

	def test_open_paid_request_blocks_deletion(self):
		self.paid_request()
		self.as_seeker()
		with self.assertRaises(deletion.OpenPaidRequest):
			account_api.delete_account("DELETE")
		self.assertTrue(frappe.db.exists("App User", self.seeker.name))

	def test_unpaid_request_is_closed_and_kept(self):
		out = self.create()
		self.as_seeker()
		account_api.delete_account("DELETE")
		frappe.set_user("Administrator")
		req = frappe.get_doc("Search Request", out["name"])
		self.assertEqual(req.status, "closed_lost")
		self.assertTrue(req.seeker.startswith("deleted-"))


class TestDeleteAccount(MobileTestCase):
	def test_confirm_required(self):
		self.as_me()
		with self.assertRaises(frappe.ValidationError):
			account_api.delete_account()
		with self.assertRaises(frappe.ValidationError):
			account_api.delete_account("yes")

	def test_needs_login(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			account_api.delete_account("DELETE")

	def test_anonymises_and_takes_listings_down(self):
		phone, user = self.me.phone, self.me.user
		token = issue_token(user)
		unit = self.unit()
		listing = self.live(unit, advertiser=self.me)
		draft = frappe.get_doc(
			{
				"doctype": "Listing",
				"advertiser": self.me.name,
				"advertiser_role": "owner",
				"purpose": "rent",
				"status": "draft",
			}
		).insert(ignore_permissions=True)
		frappe.get_doc({"doctype": "Favorite", "user": self.me.name, "unit": unit.name}).insert(
			ignore_permissions=True
		)
		push.register(self.me.name, TOKEN, "android")
		# Frappe makes this in a job on User insert (frappe.enqueue is patched in tests).
		from frappe.core.doctype.user.user import create_contact

		create_contact(frappe.get_doc("User", user), ignore_mandatory=True)
		self.assertTrue(frappe.db.exists("Contact", {"user": user}))

		self.as_me()
		self.assertEqual(account_api.delete_account("DELETE"), {"ok": True})
		frappe.set_user("Administrator")

		self.assertFalse(frappe.db.exists("App User", phone))
		self.assertFalse(frappe.db.exists("App User", {"phone": phone}))
		self.assertFalse(frappe.db.exists("User", user))
		for name in (listing.name, draft.name):
			row = frappe.db.get_value("Listing", name, ["status", "advertiser"], as_dict=True)
			self.assertEqual(row.status, "removed")
			self.assertTrue(row.advertiser.startswith("deleted-"))
		anon = frappe.get_doc("App User", row.advertiser)
		self.assertEqual((anon.full_name, anon.verified), ("", 0))
		new_user = frappe.get_doc("User", anon.user)
		self.assertEqual(new_user.enabled, 0)
		self.assertNotIn(phone.lstrip("+"), new_user.name)
		self.assertFalse(new_user.mobile_no)
		self.assertFalse(new_user.api_key)
		self.assertNotEqual(token.split(":")[0], new_user.api_key)
		self.assertEqual(frappe.get_all("Favorite", {"user": anon.name}), [])
		self.assertEqual(frappe.get_all("Push Device", {"user": anon.name}), [])
		self.assertEqual(frappe.get_all("Contact", {"user": ["in", (user, new_user.name)]}), [])
		self.assertFalse(frappe.db.exists("Contact Phone", {"phone": ["like", f"%{phone[-8:]}%"]}))

		# The same phone can sign up again as a new account.
		again, created = get_or_create_app_user(phone)
		self.assertTrue(created)
		self.assertEqual(again.phone, phone)
		self.assertNotEqual(again.name, anon.name)
