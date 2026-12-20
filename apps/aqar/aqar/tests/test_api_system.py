import frappe
from frappe.tests.utils import FrappeTestCase

import aqar
from aqar.api.system import ping


class TestSystemAPI(FrappeTestCase):
	def test_ping_returns_status_and_version(self):
		result = ping()
		self.assertTrue(result["ok"])
		self.assertEqual(result["app"], "aqar")
		self.assertEqual(result["version"], aqar.__version__)

	def test_ping_works_for_guest(self):
		frappe.set_user("Guest")
		try:
			self.assertEqual(ping()["user"], "Guest")
		finally:
			frappe.set_user("Administrator")

	def test_ping_is_whitelisted_for_guests(self):
		self.assertIn(ping, frappe.guest_methods)
