# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, now_datetime

from aqar import settings
from aqar.dawarly import status as S

# Moves only a system flow may make (a Kanban drag or a form edit can't).
_GUARDED = {
	"paid": ("from_payment", "دوّرلي requests become paid only when their payment arrives"),
	"refunded": ("from_payment", "Refund from the form's Refund button; the status follows the gateway"),
	"closed_won": ("from_deal", "Record a Deal for this request to close it as won"),
}


class SearchRequest(Document):
	def validate(self):
		for field in ("budget_min", "budget_max", "bedrooms_min"):
			if (self.get(field) or 0) < 0:
				frappe.throw(_("{0} can't be negative").format(self.meta.get_label(field)))
		if self.budget_min and self.budget_max and self.budget_min > self.budget_max:
			frappe.throw(_("Minimum budget is more than the maximum"))
		self.validate_districts()
		self.validate_status()
		if self.status == "paid":
			self.fee_paid = 1
		if self.fee_paid and not self.sla_due:
			self.sla_due = add_to_date(now_datetime(), hours=int(settings.get("sla_hours")))

	def validate_status(self):
		before = self.get_doc_before_save()
		old = before.status if before else None
		# Assigning an agent to a paid request means someone is on it.
		if self.status == "paid" and old == "paid" and self.assigned_to:
			self.status = "searching"
		if old == self.status or (old is None and self.status == "new"):
			return
		try:
			S.check(old or "new", self.status)
		except S.InvalidTransition:
			frappe.throw(
				_("Can't move this request from {0} to {1}").format(
					S.LABELS_AR.get(old or "new", old), S.LABELS_AR.get(self.status, self.status)
				),
				title=_("Not allowed"),
			)
		guard = _GUARDED.get(self.status)
		if guard and not self.flags.get(guard[0]):
			frappe.throw(_(guard[1]), title=_("Not allowed"))
		if self.status == "closed_lost" and not (self.closed_reason or "").strip():
			frappe.throw(_("Write why the request was closed in Closed / Refund Reason"))

	def validate_districts(self):
		if not self.districts:
			return
		value = frappe.parse_json(self.districts) if isinstance(self.districts, str) else self.districts
		if not isinstance(value, list) or not all(isinstance(d, str) and d.strip() for d in value):
			frappe.throw(_("Districts must be a JSON list of names"))
		self.districts = frappe.as_json([d.strip() for d in value], indent=None)
