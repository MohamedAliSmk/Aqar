from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from aqar.auth import otp
from aqar.messaging import sms, whatsapp


class TestWhatsApp(FrappeTestCase):
	def test_otp_payload(self):
		body = whatsapp.otp_payload("+201001112233", "123456", "login_code", "ar")
		self.assertEqual(body["to"], "201001112233")
		self.assertEqual(body["template"]["name"], "login_code")
		self.assertEqual(body["template"]["language"]["code"], "ar")
		body_param, button = body["template"]["components"]
		self.assertEqual(body_param["parameters"][0]["text"], "123456")
		self.assertEqual(button["sub_type"], "url")
		self.assertEqual(button["parameters"][0]["text"], "123456")

	def test_not_configured(self):
		settings = frappe.get_doc("App Settings")
		settings.whatsapp_phone_number_id = None
		settings.save()
		self.addCleanup(frappe.db.rollback)
		with self.assertRaises(whatsapp.WhatsAppNotConfigured):
			whatsapp.send_otp("+201001112233", "123456")

	@patch("aqar.messaging.whatsapp.requests.post")
	def test_send_posts_to_graph_api(self, post):
		settings = frappe.get_doc("App Settings")
		settings.update(
			{
				"whatsapp_phone_number_id": "1234",
				"whatsapp_access_token": "secret-token",
				"whatsapp_otp_template": "login_code",
			}
		)
		settings.save()
		self.addCleanup(frappe.db.rollback)
		post.return_value = MagicMock(json=lambda: {"messages": [{"id": "wamid.1"}]})

		self.assertEqual(whatsapp.send_otp("+201001112233", "123456"), "wamid.1")
		url = post.call_args.args[0]
		self.assertIn("/1234/messages", url)
		self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer secret-token")


class TestDeliver(FrappeTestCase):
	@patch("aqar.auth.otp.sms.send")
	@patch("aqar.auth.otp.whatsapp.send_otp", return_value="wamid.1")
	def test_whatsapp_first(self, wa, sms_send):
		self.assertEqual(otp.deliver("+201001112233", "123456"), "whatsapp")
		sms_send.assert_not_called()

	@patch("aqar.auth.otp.sms.send", return_value="ok")
	@patch("aqar.auth.otp.whatsapp.send_otp", side_effect=RuntimeError("down"))
	def test_sms_fallback_on_error(self, wa, sms_send):
		self.assertEqual(otp.deliver("+201001112233", "123456"), "sms")
		self.assertIn("123456", sms_send.call_args.args[1])

	@patch("aqar.auth.otp.sms.send", side_effect=sms.SMSNotConfigured)
	@patch("aqar.auth.otp.whatsapp.send_otp", side_effect=whatsapp.WhatsAppNotConfigured)
	def test_both_unavailable(self, wa, sms_send):
		self.assertEqual(otp.deliver("+201001112233", "123456"), "failed")

	def test_sms_requires_provider(self):
		settings = frappe.get_doc("App Settings")
		settings.sms_provider = ""
		settings.save()
		self.addCleanup(frappe.db.rollback)
		with self.assertRaises(sms.SMSNotConfigured):
			sms.send("+201001112233", "hi")
