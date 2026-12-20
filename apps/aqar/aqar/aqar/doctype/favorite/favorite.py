# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class Favorite(Document):
	def validate(self):
		if frappe.db.exists("Favorite", {"user": self.user, "unit": self.unit, "name": ["!=", self.name]}):
			frappe.throw(_("The unit is already in favorites"), frappe.DuplicateEntryError)
