"""Shared setup for search / unit page tests: units with live listings."""

from itertools import count
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_to_date, now_datetime

from aqar.dedup.units import refresh_canonical
from aqar.tests.utils import make_app_user, make_unit

# Points around New Cairo (5th settlement) and one far away in Sheikh Zayed.
NEW_CAIRO = (30.0131, 31.4914)
REHAB = (30.0595, 31.4917)
ZAYED = (30.0444, 30.9796)

_phones = count(1)


class SearchTestCase(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("aqar_search_test")
		self.addCleanup(frappe.db.rollback, save_point="aqar_search_test")
		self.addCleanup(frappe.set_user, "Administrator")
		self.enqueue = patch("frappe.enqueue").start()
		self.addCleanup(patch.stopall)
		# SQL search unless a test opts in (the dev site may point at a real Meilisearch).
		self.meili_configured = patch("aqar.search.meili.configured", return_value=False).start()
		frappe.local.flags.pop("aqar_search_sync", None)
		# Only this test's units: hide every other active unit already in the site.
		frappe.db.sql("update `tabProperty Unit` set status = 'archived' where status = 'active'")
		self._minute = 0

	def user(self, role="owner", name=None):
		phone = f"+2010{next(_phones) + 40000000:08d}"
		return make_app_user(phone, role=role, full_name=name)

	def unit(self, where=NEW_CAIRO, **kw):
		return make_unit(lat=where[0], lng=where[1], **kw)

	def live(
		self,
		unit,
		advertiser=None,
		role="owner",
		purpose="rent",
		price=15000,
		furnished=0,
		minutes_ago=None,
		images=3,
		**kw,
	):
		"""An active listing on `unit`, created `minutes_ago` (newer listings by default)."""
		advertiser = advertiser or self.user(role)
		doc = frappe.get_doc(
			{
				"doctype": "Listing",
				"advertiser": advertiser.name,
				"advertiser_role": role,
				"purpose": purpose,
				"price_egp": price,
				"payment": "monthly" if purpose == "rent" else "cash",
				"furnished": furnished,
				"title": kw.pop("title", f"شقة {unit.bedrooms} غرف"),
				"description": kw.pop("description", "شقة حلوة"),
				"status": kw.pop("status", "active"),
				"unit": unit.name,
				"images": [
					{
						"file_url": f"/files/{unit.name}-{advertiser.name}-{i}.jpg",
						"sort_order": i,
						"is_cover": int(i == 0),
					}
					for i in range(images)
				],
				**kw,
			}
		)
		doc.flags.ignore_listing_limit = True
		doc.insert(ignore_permissions=True)
		if minutes_ago is None:
			self._minute += 1
			minutes_ago = 1000 - self._minute
		frappe.db.set_value(
			"Listing",
			doc.name,
			"creation",
			add_to_date(now_datetime(), minutes=-minutes_ago),
			update_modified=False,
		)
		refresh_canonical(unit.name)
		return doc
