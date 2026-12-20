# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from aqar.utils.phone import InvalidPhone, normalize_phone


class AppUser(Document):
	def autoname(self):
		# Named by phone; normalise first so 010... and +2010... are one record.
		self.normalize_phone()
		self.name = self.phone

	def validate(self):
		self.normalize_phone()
		if self.full_name:
			self.full_name = " ".join(self.full_name.split())

	def on_update(self):
		if self.user:
			from aqar.auth.users import sync_roles

			sync_roles(self.user, self.role)
			if self.full_name and self.has_value_changed("full_name"):
				frappe.db.set_value("User", self.user, "first_name", self.full_name)

	def normalize_phone(self):
		try:
			self.phone = normalize_phone(self.phone)
		except InvalidPhone:
			frappe.throw(_("Phone must be an Egyptian mobile number, e.g. 01001234567"))

	def refresh_active_listings_count(self):
		count = frappe.db.count("Listing", {"advertiser": self.name, "status": "active"})
		self.db_set("active_listings_count", count, update_modified=False)
