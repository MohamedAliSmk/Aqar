# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class Deal(Document):
	def validate(self):
		for field in ("final_price", "commission_egp"):
			if (self.get(field) or 0) < 0:
				frappe.throw(_("{0} can't be negative").format(self.meta.get_label(field)))
