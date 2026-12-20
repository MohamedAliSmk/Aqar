# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, now_datetime

from aqar import settings


class SearchRequest(Document):
	def validate(self):
		for field in ("budget_min", "budget_max", "bedrooms_min"):
			if (self.get(field) or 0) < 0:
				frappe.throw(_("{0} can't be negative").format(self.meta.get_label(field)))
		if self.budget_min and self.budget_max and self.budget_min > self.budget_max:
			frappe.throw(_("Minimum budget is more than the maximum"))
		self.validate_districts()
		if self.status == "paid":
			self.fee_paid = 1
		if self.fee_paid and not self.sla_due:
			self.sla_due = add_to_date(now_datetime(), hours=int(settings.get("sla_hours")))

	def validate_districts(self):
		if not self.districts:
			return
		value = frappe.parse_json(self.districts) if isinstance(self.districts, str) else self.districts
		if not isinstance(value, list) or not all(isinstance(d, str) and d.strip() for d in value):
			frappe.throw(_("Districts must be a JSON list of names"))
		self.districts = frappe.as_json([d.strip() for d in value], indent=None)
