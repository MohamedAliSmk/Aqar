# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class DedupCandidate(Document):
	def validate(self):
		if not 0 <= (self.score or 0) <= 100:
			frappe.throw(_("Score must be between 0 and 100"))
		if self.decision != "pending" and self.has_value_changed("decision"):
			self.reviewed_by = frappe.session.user
