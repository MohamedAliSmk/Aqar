# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from aqar import settings
from aqar.dawarly import money
from aqar.dawarly import status as S


class Deal(Document):
	def validate(self):
		for field in ("final_price", "commission_egp"):
			if (self.get(field) or 0) < 0:
				frappe.throw(_("{0} can't be negative").format(self.meta.get_label(field)))
		if self.listing and not self.unit:
			self.unit = frappe.db.get_value("Listing", self.listing, "unit")
		if self.request:
			if self.is_new() and frappe.db.exists(
				"Deal", {"request": self.request, "name": ["!=", self.name]}
			):
				frappe.throw(_("This request already has a deal"))
			self.purpose = self.purpose or frappe.db.get_value("Search Request", self.request, "purpose")
		if not self.commission_egp:
			self.set_commission()

	def set_commission(self):
		fee = 0
		if self.request:
			fee = (
				frappe.db.get_value(
					"Payment",
					{"reference_doctype": "Search Request", "reference_name": self.request, "status": "paid"},
					"amount",
				)
				or 0
			)
		commission, credit = money.commission(
			self.purpose,
			self.final_price,
			settings.get("rent_commission_pct"),
			frappe.get_cached_doc("App Settings").sale_commission_pct,
			fee,
		)
		if commission is not None:
			self.commission_egp, self.fee_credit_egp = commission, credit

	def after_insert(self):
		if not self.request:
			return
		req = frappe.get_doc("Search Request", self.request)
		if req.status == "closed_won":
			return
		if not S.can_move(req.status, "closed_won"):
			frappe.throw(
				_("Request {0} is {1}; only an open request can be closed with a deal").format(
					req.name, req.status
				)
			)
		req.flags.from_deal = True
		req.status = "closed_won"
		req.save(ignore_permissions=True)
