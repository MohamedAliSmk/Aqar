import frappe
from frappe.tests.utils import FrappeTestCase

from aqar.tests.utils import make_app_user, make_listing, make_unit


class TestRowPermissions(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("aqar_perm_test")
		self.addCleanup(frappe.db.rollback, save_point="aqar_perm_test")
		self.addCleanup(frappe.set_user, "Administrator")

		self.alice = make_app_user("+201007770001", role="owner")
		self.bob = make_app_user("+201007770002", role="broker")
		self.sara = make_app_user("+201007770003")  # seeker only
		self.alice_listing = make_listing(self.alice.name)
		self.bob_listing = make_listing(self.bob.name)
		self.unit = make_unit()
		self.sara_request = frappe.get_doc(
			{"doctype": "Search Request", "seeker": self.sara.name, "purpose": "rent"}
		).insert()
		self.other_request = frappe.get_doc(
			{"doctype": "Search Request", "seeker": self.alice.name, "purpose": "rent"}
		).insert()
		self.sara_request.db_set("status", "searching")
		self.suggestion = frappe.get_doc(
			{"doctype": "Request Suggestion", "request": self.sara_request.name, "unit": self.unit.name}
		).insert()

	def names(self, doctype):
		return {r.name for r in frappe.get_list(doctype)}

	def test_advertiser_sees_only_own_listings(self):
		frappe.set_user(self.alice.user)
		self.assertEqual(self.names("Listing"), {self.alice_listing.name})
		self.assertTrue(frappe.has_permission("Listing", "write", self.alice_listing.name))
		self.assertFalse(frappe.has_permission("Listing", "read", self.bob_listing.name))

	def test_advertiser_cannot_change_status_field(self):
		frappe.set_user(self.alice.user)
		doc = frappe.get_doc("Listing", self.alice_listing.name)
		doc.status = "active"
		doc.title = "عنوان جديد"
		doc.save()
		doc.reload()
		self.assertEqual(doc.title, "عنوان جديد")
		self.assertEqual(doc.status, "draft")  # permlevel 1: read only for advertisers

	def test_advertiser_cannot_create_listing_for_someone_else(self):
		frappe.set_user(self.alice.user)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(
				{"doctype": "Listing", "advertiser": self.bob.name, "advertiser_role": "broker", "purpose": "rent"}
			).insert()

	def test_seeker_cannot_read_listings_or_units(self):
		frappe.set_user(self.sara.user)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_list("Listing")
		with self.assertRaises(frappe.PermissionError):
			frappe.get_list("Property Unit")

	def test_seeker_sees_own_requests_and_suggestions(self):
		frappe.set_user(self.sara.user)
		self.assertEqual(self.names("Search Request"), {self.sara_request.name})
		self.assertEqual(self.names("Request Suggestion"), {self.suggestion.name})
		self.assertFalse(frappe.has_permission("Search Request", "read", self.other_request.name))

	def test_app_user_sees_only_self(self):
		frappe.set_user(self.sara.user)
		self.assertEqual(self.names("App User"), {self.sara.name})

	def test_app_user_edits_profile_only_through_the_api(self):
		frappe.set_user(self.sara.user)
		doc = frappe.get_doc("App User", self.sara.name)
		doc.verified = 0
		with self.assertRaises(frappe.PermissionError):
			doc.save()

	def test_ops_agent_sees_everything(self):
		ops = frappe.get_doc(
			{
				"doctype": "User",
				"email": "ops-test@example.com",
				"first_name": "Ops",
				"send_welcome_email": 0,
				"roles": [{"role": "Ops Agent"}],
			}
		).insert(ignore_permissions=True)
		frappe.set_user(ops.name)
		self.assertTrue({self.alice_listing.name, self.bob_listing.name} <= self.names("Listing"))
		self.assertIn(self.unit.name, self.names("Property Unit"))
		self.assertTrue(frappe.has_permission("Dedup Candidate", "create"))
		self.assertFalse(frappe.has_permission("App Settings", "write"))

	def test_guest_sees_nothing(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			frappe.get_list("Listing")
