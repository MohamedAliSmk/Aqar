# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class AppSettings(Document):
	def validate(self):
		auto, review = self.dedup_auto_attach_min or 75, self.dedup_manual_review_min or 45
		if not 0 < review < auto <= 100:
			frappe.throw(_("Need 0 < manual review score < auto-attach score ≤ 100"))
		for field in (
			"otp_sends_per_hour",
			"otp_ttl_minutes",
			"otp_max_attempts",
			"free_listing_limit",
			"listing_expiry_days",
			"reports_to_hide",
			"sla_hours",
		):
			if self.get(field) is not None and self.get(field) < 0:
				frappe.throw(_("{0} can't be negative").format(self.meta.get_label(field)))
