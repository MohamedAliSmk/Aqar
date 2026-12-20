from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from aqar.api import account, auth
from aqar.auth import otp
from aqar.auth.users import placeholder_email
from aqar.tests.utils import clear_otp_state

PHONE = "+201001112233"


class AuthTestCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("aqar_auth_test")
		self.addCleanup(frappe.db.rollback, save_point="aqar_auth_test")
		clear_otp_state(PHONE)
		self.enqueue = patch("aqar.auth.otp.frappe.enqueue").start()
		self.addCleanup(patch.stopall)
		self.addCleanup(clear_otp_state, PHONE)
		self.addCleanup(frappe.set_user, "Administrator")

	def sent_code(self) -> str:
		"""The code passed to the delivery job by the last send_otp call."""
		return self.enqueue.call_args.kwargs["code"]

	def login(self, phone=PHONE) -> dict:
		auth.send_otp(phone)
		return auth.verify_otp(phone, self.sent_code())


class TestSendOTP(AuthTestCase):
	def test_normalises_phone_and_enqueues_delivery(self):
		result = auth.send_otp("01001112233")
		self.assertEqual(result["phone"], PHONE)
		self.assertEqual(result["sends_left"], 2)
		self.assertGreater(result["expires_in"], 0)
		self.enqueue.assert_called_once()
		kwargs = self.enqueue.call_args.kwargs
		self.assertEqual(self.enqueue.call_args.args[0], "aqar.auth.otp.deliver")
		self.assertEqual(kwargs["phone"], PHONE)
		self.assertRegex(kwargs["code"], r"^\d{6}$")
		self.assertTrue(kwargs["enqueue_after_commit"])

	def test_code_is_not_stored_in_plain_text(self):
		auth.send_otp(PHONE)
		state = frappe.cache.get_value(f"aqar:otp:{PHONE}")
		self.assertNotIn(self.sent_code(), str(state))

	def test_rejects_invalid_phone(self):
		with self.assertRaises(frappe.ValidationError):
			auth.send_otp("12345")
		self.enqueue.assert_not_called()

	def test_three_sends_per_hour(self):
		for _ in range(3):
			auth.send_otp(PHONE)
		with self.assertRaises(otp.OTPRateLimited):
			auth.send_otp("01001112233")  # same phone, other format
		self.assertEqual(self.enqueue.call_count, 3)

	def test_limit_is_per_phone(self):
		other = "+201551112233"
		self.addCleanup(clear_otp_state, other)
		for _ in range(3):
			auth.send_otp(PHONE)
		auth.send_otp(other)  # not limited

	def test_is_guest_post_only(self):
		self.assertIn(auth.send_otp, frappe.guest_methods)
		self.assertIn(auth.verify_otp, frappe.guest_methods)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[auth.send_otp], ["POST"])


class TestVerifyOTP(AuthTestCase):
	def test_creates_account_and_returns_token(self):
		result = self.login()
		self.assertTrue(result["is_new"])
		self.assertEqual(result["user"]["phone"], PHONE)
		self.assertTrue(result["user"]["verified"])
		self.assertEqual(result["user"]["role"], "seeker")

		user = placeholder_email(PHONE)
		self.assertEqual(frappe.db.get_value("App User", PHONE, "user"), user)
		self.assertEqual(frappe.db.get_value("User", user, "user_type"), "Website User")
		self.assertIn("Seeker", frappe.get_roles(user))
		self.assertNotIn("Advertiser", frappe.get_roles(user))

		key, secret = result["token"].split(":")
		self.assertEqual(frappe.db.get_value("User", user, "api_key"), key)
		self.assertEqual(frappe.utils.password.get_decrypted_password("User", user, "api_secret"), secret)

	def test_second_login_reuses_account_and_token(self):
		first = self.login()
		clear_otp_state(PHONE)
		second = self.login()
		self.assertFalse(second["is_new"])
		self.assertEqual(first["token"], second["token"])
		self.assertEqual(frappe.db.count("App User", {"phone": PHONE}), 1)

	def test_code_works_once(self):
		auth.send_otp(PHONE)
		code = self.sent_code()
		auth.verify_otp(PHONE, code)
		with self.assertRaises(frappe.AuthenticationError):
			auth.verify_otp(PHONE, code)

	def test_accepts_arabic_digits(self):
		auth.send_otp(PHONE)
		arabic = self.sent_code().translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
		self.assertEqual(auth.verify_otp(PHONE, arabic)["user"]["phone"], PHONE)

	def test_wrong_code(self):
		auth.send_otp(PHONE)
		wrong = "000000" if self.sent_code() != "000000" else "111111"
		with self.assertRaises(frappe.AuthenticationError):
			auth.verify_otp(PHONE, wrong)
		self.assertFalse(frappe.db.exists("App User", PHONE))

	def test_code_dropped_after_max_attempts(self):
		auth.send_otp(PHONE)
		code = self.sent_code()
		wrong = "000000" if code != "000000" else "111111"
		for _ in range(5):
			with self.assertRaises(frappe.AuthenticationError):
				auth.verify_otp(PHONE, wrong)
		with self.assertRaises(frappe.AuthenticationError):
			auth.verify_otp(PHONE, code)

	def test_malformed_code(self):
		auth.send_otp(PHONE)
		for bad in ("", "12345", "1234567", "abcdef"):
			with self.subTest(code=bad), self.assertRaises(frappe.ValidationError):
				auth.verify_otp(PHONE, bad)

	def test_no_code_requested(self):
		with self.assertRaises(frappe.AuthenticationError):
			auth.verify_otp(PHONE, "123456")


class TestSessionEndpoints(AuthTestCase):
	def test_me_and_logout(self):
		token = self.login()["token"]
		user = placeholder_email(PHONE)
		frappe.set_user(user)
		self.assertEqual(auth.me()["phone"], PHONE)

		auth.logout()
		frappe.set_user("Administrator")
		new_secret = frappe.utils.password.get_decrypted_password("User", user, "api_secret")
		self.assertNotEqual(token.split(":")[1], new_secret)

	def test_me_requires_app_user(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			auth.me()
		self.assertNotIn(auth.me, frappe.guest_methods)


class TestUpdateProfile(AuthTestCase):
	def setUp(self):
		super().setUp()
		self.login()
		self.user = placeholder_email(PHONE)
		frappe.set_user(self.user)

	def test_update_name_and_role(self):
		result = account.update_profile(full_name="  محمد   علي ", role="owner")
		self.assertEqual(result["full_name"], "محمد علي")
		self.assertEqual(result["role"], "owner")
		frappe.set_user("Administrator")
		self.assertIn("Advertiser", frappe.get_roles(self.user))
		self.assertEqual(frappe.db.get_value("User", self.user, "first_name"), "محمد علي")

	def test_rejects_bad_input(self):
		with self.assertRaises(frappe.ValidationError):
			account.update_profile(role="admin")
		with self.assertRaises(frappe.ValidationError):
			account.update_profile(full_name="   ")
		with self.assertRaises(frappe.ValidationError):
			account.update_profile(full_name="x" * 81)

	def test_guest_cannot_update(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			account.update_profile(full_name="x")
