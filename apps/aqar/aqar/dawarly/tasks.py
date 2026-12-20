"""Scheduled دوّرلي work."""

import frappe

from aqar.dawarly import service

SLA_REASON = "Automatic refund: no suggestion within the SLA"


def check_sla():
	"""Hourly: refund paid requests that got no suggestion in time (PRD FR-3 SLA).

	The seeker can avoid this by extending (request.extend) before the deadline.
	"""
	for name in service.overdue_requests():
		try:
			service.refund_request(name, SLA_REASON)
			frappe.db.commit()
		except Exception:  # noqa: BLE001 -- one bad request must not block the others
			frappe.db.rollback()
			frappe.log_error(
				title="دوّرلي SLA refund failed", reference_doctype="Search Request", reference_name=name
			)
