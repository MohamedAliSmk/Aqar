from urllib.parse import parse_qs, urlparse

import frappe
from frappe.utils import add_days, today

from aqar.api import favorite
from aqar.api import listing as listing_api
from aqar.api import unit as api
from aqar.listings import tasks
from aqar.tests.search_fixtures import SearchTestCase


class TestUnitPage(SearchTestCase):
	def setUp(self):
		super().setUp()
		self.u = self.unit(amenities='["elevator", "parking"]', floor=4, compound="ميفيدا")
		self.broker = self.user("broker", "أحمد السمسار")
		self.owner = self.user("owner", "منى علي")
		self.b_listing = self.live(self.u, self.broker, role="broker", price=16000, title="سمسار", images=2)
		self.o_listing = self.live(self.u, self.owner, role="owner", price=15000, title="مالك", images=3)

	def test_get_owner_first_and_gallery(self):
		frappe.set_user("Guest")
		out = api.get(self.u.name)
		self.assertEqual(out["title"], "مالك")
		self.assertEqual(
			[a["listing"] for a in out["advertisers"]], [self.o_listing.name, self.b_listing.name]
		)
		owner = out["advertisers"][0]
		self.assertEqual((owner["role"], owner["display_name"], owner["price_egp"]), ("owner", "منى", 15000))
		self.assertNotIn("phone", owner)
		self.assertFalse(owner["is_mine"])
		# Gallery: the owner's photos first, then the broker's, no repeats.
		self.assertEqual(len(out["images"]), 5)
		self.assertTrue(all(self.owner.name in u for u in out["images"][:3]))
		self.assertEqual(out["amenities"], ["elevator", "parking"])
		self.assertEqual((out["floor"], out["compound"], out["purposes"]), (4, "ميفيدا", ["rent"]))
		self.assertFalse(out["is_favorite"])

	def test_display_name_falls_back_to_role(self):
		frappe.db.set_value("App User", self.broker.name, "full_name", "")
		out = api.get(self.u.name)
		self.assertEqual(out["advertisers"][1]["display_name"], "سمسار")

	def test_not_available(self):
		for status in ("rented", "sold", "archived"):
			frappe.db.set_value("Property Unit", self.u.name, "status", status)
			with self.subTest(status=status), self.assertRaises(api.UnitNotAvailable):
				api.get(self.u.name)
		with self.assertRaises(frappe.DoesNotExistError):
			api.get("nope")
		lonely = self.unit()
		self.live(lonely, status="review")
		with self.assertRaises(frappe.DoesNotExistError):
			api.get(lonely.name)

	def test_is_mine_and_is_favorite(self):
		frappe.set_user(self.owner.user)
		favorite.toggle(self.u.name)
		out = api.get(self.u.name)
		self.assertTrue(out["is_favorite"])
		self.assertTrue(out["advertisers"][0]["is_mine"])
		self.assertFalse(out["advertisers"][1]["is_mine"])


class TestContact(SearchTestCase):
	def setUp(self):
		super().setUp()
		self.u = self.unit()
		self.owner = self.user("owner", "منى")
		self.listing = self.live(self.u, self.owner, title="شقة 3 غرف للإيجار")
		self.seeker = self.user("seeker")
		key = frappe.cache.make_key(f"aqar:contact:{self.seeker.name}")
		frappe.cache.delete(key)
		self.addCleanup(frappe.cache.delete, key)

	def test_requires_login(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			api.contact(self.listing.name, "whatsapp")

	def test_logs_and_returns_links(self):
		frappe.set_user(self.seeker.user)
		out = api.contact(self.listing.name, "whatsapp")
		phone = self.owner.phone
		self.assertEqual(out["phone"], phone)
		self.assertEqual(out["tel_url"], f"tel:{phone}")
		url = urlparse(out["whatsapp_url"])
		self.assertEqual((url.netloc, url.path), ("wa.me", "/" + phone.lstrip("+")))
		text = parse_qs(url.query)["text"][0]
		self.assertIn("شقة 3 غرف للإيجار", text)
		self.assertIn(f"/m/unit/{self.u.name}", text)
		api.contact(self.listing.name, "call")
		logs = frappe.get_all(
			"Unit Contact",
			filters={"listing": self.listing.name},
			fields=["user", "advertiser", "unit", "channel"],
		)
		self.assertEqual(
			sorted((r.channel, r.user, r.advertiser, r.unit) for r in logs),
			[
				("call", self.seeker.name, self.owner.name, self.u.name),
				("whatsapp", self.seeker.name, self.owner.name, self.u.name),
			],
		)

	def test_own_listing_not_logged(self):
		frappe.set_user(self.owner.user)
		api.contact(self.listing.name, "call")
		self.assertEqual(frappe.db.count("Unit Contact", {"listing": self.listing.name}), 0)

	def test_validation(self):
		frappe.set_user(self.seeker.user)
		with self.assertRaises(frappe.ValidationError):
			api.contact(self.listing.name, "sms")
		draft = self.live(self.u, status="draft")
		with self.assertRaises(frappe.DoesNotExistError):
			api.contact(draft.name, "call")
		frappe.db.set_value("Property Unit", self.u.name, "status", "rented")
		with self.assertRaises(frappe.DoesNotExistError):
			api.contact(self.listing.name, "call")

	def test_rate_limit(self):
		frappe.set_user(self.seeker.user)
		for _ in range(30):
			api.contact(self.listing.name, "call")
		with self.assertRaises(frappe.TooManyRequestsError):
			api.contact(self.listing.name, "call")


class TestFavorites(SearchTestCase):
	def test_toggle_and_mine(self):
		me = self.user("seeker")
		u1, u2 = self.unit(), self.unit()
		self.live(u1)
		self.live(u2)
		frappe.set_user(me.user)
		self.assertTrue(favorite.toggle(u1.name)["favorite"])
		self.assertTrue(favorite.toggle(u2.name)["favorite"])
		self.assertEqual({r["name"] for r in favorite.mine()["results"]}, {u1.name, u2.name})
		self.assertFalse(favorite.toggle(u1.name)["favorite"])
		frappe.db.set_value("Property Unit", u2.name, "status", "rented")
		self.assertEqual(favorite.mine(), {"results": [], "unavailable": [u2.name]})

	def test_needs_login_and_unit(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			favorite.toggle("x")
		frappe.set_user(self.user("seeker").user)
		with self.assertRaises(frappe.DoesNotExistError):
			favorite.toggle("no-such-unit")


class TestUpdateStatus(SearchTestCase):
	def setUp(self):
		super().setUp()
		self.u = self.unit()
		self.owner = self.user("owner")
		self.broker = self.user("broker")
		self.o = self.live(self.u, self.owner, role="owner")
		self.b = self.live(self.u, self.broker, role="broker")

	def status(self, name):
		return frappe.db.get_value("Listing", name, "status")

	def test_only_own_listing(self):
		frappe.set_user(self.broker.user)
		with self.assertRaises(frappe.DoesNotExistError):
			listing_api.update_status(self.o.name, "stop")
		with self.assertRaises(frappe.ValidationError):
			listing_api.update_status(self.b.name, "delete")

	def test_stop_then_renew(self):
		frappe.set_user(self.broker.user)
		self.assertEqual(listing_api.update_status(self.b.name, "stop")["status"], "removed")
		self.assertEqual(self.status(self.b.name), "removed")
		with self.assertRaises(frappe.ValidationError):
			listing_api.update_status(self.b.name, "stop")
		frappe.db.set_value("Listing", self.b.name, "expires_on", add_days(today(), -1))
		out = listing_api.update_status(self.b.name, "renew")
		self.assertEqual(out["status"], "active")
		self.assertEqual(out["expires_on"], str(add_days(today(), 30)))

	def test_renew_respects_free_limit(self):
		frappe.set_user(self.broker.user)
		listing_api.update_status(self.b.name, "stop")
		for _ in range(3):
			other = self.unit()
			doc = self.live(other, self.broker, role="broker")
		self.assertEqual(self.status(doc.name), "active")
		with self.assertRaises(frappe.ValidationError):
			listing_api.update_status(self.b.name, "renew")

	def test_owner_rented_closes_unit_and_every_listing(self):
		frappe.set_user(self.owner.user)
		out = listing_api.update_status(self.o.name, "rented")
		self.assertTrue(out["unit_closed"])
		self.assertEqual(sorted(out["expired"]), sorted([self.o.name, self.b.name]))
		self.assertEqual(frappe.db.get_value("Property Unit", self.u.name, "status"), "rented")
		self.assertEqual((self.status(self.o.name), self.status(self.b.name)), ("expired", "expired"))
		with self.assertRaises(frappe.ValidationError):
			listing_api.update_status(self.o.name, "renew")

	def test_sale_closes_as_sold(self):
		u = self.unit()
		sale = self.live(u, self.owner, purpose="sale", price=2_000_000)
		frappe.set_user(self.owner.user)
		listing_api.update_status(sale.name, "rented")
		self.assertEqual(frappe.db.get_value("Property Unit", u.name, "status"), "sold")

	def test_broker_on_shared_unit_only_ends_own_listing(self):
		frappe.set_user(self.broker.user)
		out = listing_api.update_status(self.b.name, "rented")
		self.assertFalse(out["unit_closed"])
		self.assertEqual(self.status(self.b.name), "expired")
		self.assertEqual(self.status(self.o.name), "active")
		self.assertEqual(frappe.db.get_value("Property Unit", self.u.name, "status"), "active")
		self.assertTrue(
			frappe.db.exists(
				"Comment",
				{
					"reference_doctype": "Property Unit",
					"reference_name": self.u.name,
					"comment_type": "Comment",
				},
			)
		)

	def test_broker_alone_closes_unit(self):
		u = self.unit()
		only = self.live(u, self.broker, role="broker")
		frappe.set_user(self.broker.user)
		self.assertTrue(listing_api.update_status(only.name, "rented")["unit_closed"])


class TestExpiry(SearchTestCase):
	def test_daily_job_expires_old_listings(self):
		u = self.unit()
		old = self.live(u)
		fresh = self.live(u)
		frappe.db.set_value("Listing", old.name, "expires_on", add_days(today(), -1))
		with self.subTest("commits per row"):
			from unittest.mock import patch

			with patch("aqar.listings.tasks.frappe.db.commit"):
				self.assertEqual(tasks.expire_listings(), [old.name])
		self.assertEqual(frappe.db.get_value("Listing", old.name, "status"), "expired")
		self.assertEqual(frappe.db.get_value("Listing", fresh.name, "status"), "active")
