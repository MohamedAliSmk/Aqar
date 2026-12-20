# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class RequestSuggestion(Document):
	def validate(self):
		if not (self.unit or self.listing or (self.external_notes or "").strip()):
			frappe.throw(_("Pick a unit or listing, or describe the outside unit in External Notes"))
		if self.listing and not self.unit:
			self.unit = frappe.db.get_value("Listing", self.listing, "unit")
