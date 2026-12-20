# Copyright (c) 2026, Aqar and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from aqar import settings


class ListingReport(Document):
	def validate(self):
		if self.is_new() and frappe.db.exists(
			"Listing Report", {"listing": self.listing, "reporter": self.reporter, "status": "open"}
		):
			frappe.throw(_("إنت بلّغت عن الإعلان ده قبل كده."))

	def after_insert(self):
		"""PRD FR-5: enough open reports hide an active listing until ops review it."""
		open_reports = frappe.db.count("Listing Report", {"listing": self.listing, "status": "open"})
		if open_reports >= int(settings.get("reports_to_hide")):
			if frappe.db.get_value("Listing", self.listing, "status") == "active":
				listing = frappe.get_doc("Listing", self.listing)
				listing.status = "review"
				listing.save(ignore_permissions=True)
