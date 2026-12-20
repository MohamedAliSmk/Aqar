# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class Payment(Document):
	def validate(self):
		if (self.amount or 0) <= 0:
			frappe.throw(_("Amount must be more than zero"))
