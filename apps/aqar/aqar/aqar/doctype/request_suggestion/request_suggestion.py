# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from aqar.dawarly import status as S

# What the seeker sees; `proposed` (auto-matched, not yet checked by ops) stays hidden.
VISIBLE = ("sent", "accepted", "rejected", "viewed")


class RequestSuggestion(Document):
	def validate(self):
		if not (self.unit or self.listing or (self.external_notes or "").strip()):
			frappe.throw(_("Pick a unit or listing, or describe the outside unit in External Notes"))
		if self.listing and not self.unit:
			self.unit = frappe.db.get_value("Listing", self.listing, "unit")
		before = self.get_doc_before_save()
		if not before or before.request != self.request or before.unit != self.unit:
			self.validate_request()
		if self.status in VISIBLE and not self.sent_at:
			self.sent_at = now_datetime()

	def validate_request(self):
		status = frappe.db.get_value("Search Request", self.request, "status")
		if not S.is_open(status or ""):
			frappe.throw(
				_("Suggestions can only go to a paid, open request (this one is {0})").format(status)
			)
		if self.unit and frappe.db.exists(
			"Request Suggestion", {"request": self.request, "unit": self.unit, "name": ["!=", self.name]}
		):
			frappe.throw(_("This unit was already suggested for this request"))

	def on_update(self):
		before = self.get_doc_before_save()
		was_visible = bool(before) and before.status in VISIBLE
		if self.status in VISIBLE and not was_visible:
			from aqar.dawarly.service import on_suggestion_sent

			on_suggestion_sent(self)
