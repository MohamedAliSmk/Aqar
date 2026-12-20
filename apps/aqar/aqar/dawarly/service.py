"""دوّرلي request flow (PRD FR-3, journey 3).

  create_request()   seeker's needs -> Search Request (new) + pending Payment
  on_paid()          payment settled -> paid, SLA clock starts, auto-matching, WhatsApp
  on_suggestion_sent() ops sent a suggestion -> shortlisted, SLA met, WhatsApp
  respond()          seeker accepts / rejects a suggestion
  extend_sla()       seeker agrees to wait longer instead of the automatic refund
  refund_request()   ops (or the SLA job) refund the fee
  on_refunded()      gateway confirmed the refund -> refunded

Status moves go through the Search Request controller, which enforces
dawarly.status and who may make each move (flags set here).
"""

import frappe
from frappe import _
from frappe.utils import add_to_date, get_datetime, now_datetime

from aqar import settings
from aqar.dawarly import notify
from aqar.dawarly import status as S
from aqar.payments import service as payments

ITEM_NAME = "رسوم جدية دوّرلي"


def set_status(req, new: str, flag: str | None = None, **values):
	"""Move a request through the machine with the controller's checks."""
	if flag:
		req.flags[flag] = True
	req.update(values)
	req.status = new
	req.save(ignore_permissions=True)
	return req


def redirect_path(request: str) -> str:
	return f"/m/requests/{request}?paid=1"


def paid_payment(request: str) -> str | None:
	return frappe.db.get_value(
		"Payment",
		{"reference_doctype": "Search Request", "reference_name": request, "status": "paid"},
		"name",
		order_by="creation desc",
	)


def create_request(seeker: str, data: dict):
	req = frappe.get_doc({"doctype": "Search Request", "seeker": seeker, "status": "new", **data})
	req.insert(ignore_permissions=True)
	start_payment(req)
	return req


def start_payment(req):
	"""A pending payment with a checkout link for a request that isn't paid yet."""
	if req.status != "new":
		frappe.throw(_("الطلب ده مدفوع خلاص."))
	current = req.payment and frappe.get_doc("Payment", req.payment)
	if current and current.status == "pending" and not current.error:
		return current
	if current and current.status == "paid":
		return current
	payment = payments.new_payment(
		req.seeker, "Search Request", req.name, float(settings.get("seeker_fee_egp"))
	)
	req.db_set("payment", payment.name)
	payments.start_checkout(payment, redirect_path(req.name), ITEM_NAME)
	payment.reload()
	return payment


# --- payment events ---------------------------------------------------------


def on_paid(request: str, payment):
	req = frappe.get_doc("Search Request", request, for_update=True)
	if req.status != "new":
		# Paid twice (two tabs, or a retry racing a late callback): ops refund the extra one.
		req.add_comment(
			"Info",
			_("Extra payment {0} arrived for a request that is already {1}").format(payment.name, req.status),
		)
		return
	set_status(req, "paid", "from_payment", payment=payment.name, fee_paid=1)
	frappe.enqueue(
		"aqar.dawarly.matching.match_request",
		queue="short",
		enqueue_after_commit=True,
		job_id=f"aqar-match-request-{req.name}",
		request=req.name,
	)
	notify.enqueue(req, "paid")


def on_refunded(request: str, payment):
	req = frappe.get_doc("Search Request", request, for_update=True)
	if req.payment != payment.name or req.status == "refunded":
		return
	if not S.can_move(req.status, "refunded"):
		req.add_comment(
			"Info", _("Payment {0} was refunded while the request is {1}").format(payment.name, req.status)
		)
		return
	set_status(req, "refunded", "from_payment")
	notify.enqueue(req, "refunded")


def refund_request(request: str, reason: str):
	"""Start refunding the request's fee. The request turns `refunded` once the gateway confirms."""
	req = frappe.get_doc("Search Request", request)
	if not S.can_move(req.status, "refunded"):
		frappe.throw(_("A {0} request can't be refunded").format(req.status))
	name = paid_payment(req.name)
	if not name:
		frappe.throw(_("This request has no paid payment to refund"))
	req.db_set("closed_reason", reason)
	payments.request_refund(frappe.get_doc("Payment", name), reason)


# --- suggestions --------------------------------------------------------------


def on_suggestion_sent(suggestion):
	"""A suggestion became visible to the seeker."""
	req = frappe.get_doc("Search Request", suggestion.request, for_update=True)
	if not req.first_suggestion_at:
		req.first_suggestion_at = now_datetime()
	if req.status in S.AWAITING_FIRST:
		set_status(req, "shortlisted")
	else:
		req.save(ignore_permissions=True)
	notify.enqueue(req, "suggestion", suggestion=suggestion.name)


def respond(suggestion, action: str, note: str = ""):
	"""Seeker accepts (wants a viewing) or rejects a suggestion.

	GUESS: accepting means "I want to see it", so the request moves to viewing
	and ops arrange the viewing (PRD: the team attends viewings).
	"""
	suggestion.status = "accepted" if action == "accept" else "rejected"
	suggestion.seeker_note = note or None
	suggestion.save(ignore_permissions=True)
	req = frappe.get_doc("Search Request", suggestion.request)
	if action == "accept" and req.status == "shortlisted":
		set_status(req, "viewing")
	req.add_comment(
		"Info",
		_("Seeker {0} suggestion {1}{2}").format(
			"accepted" if action == "accept" else "rejected",
			suggestion.name,
			f": {note}" if note else "",
		),
	)


# --- SLA ----------------------------------------------------------------------


def can_extend(req) -> bool:
	limit = frappe.get_cached_doc("App Settings").sla_max_extensions
	limit = 1 if limit is None else int(limit)
	return (
		req.status in S.AWAITING_FIRST
		and not req.first_suggestion_at
		and (req.sla_extensions or 0) < limit
		and not frappe.db.exists(
			"Payment",
			{"reference_doctype": "Search Request", "reference_name": req.name, "status": "refund_pending"},
		)
	)


def extend_sla(req):
	if not can_extend(req):
		frappe.throw(_("مينفعش تمدّ الطلب ده."))
	base = max(get_datetime(req.sla_due or now_datetime()), now_datetime())
	req.sla_due = add_to_date(base, hours=int(settings.get("sla_hours")))
	req.sla_extensions = (req.sla_extensions or 0) + 1
	req.save(ignore_permissions=True)
	req.add_comment("Info", _("Seeker extended the SLA to {0}").format(req.sla_due))
	return req


def overdue_requests() -> list[str]:
	"""Paid requests past their SLA with no suggestion sent and no refund under way."""
	return frappe.db.sql_list(
		"""select r.name from `tabSearch Request` r
		where r.status in %(statuses)s and r.fee_paid = 1
			and r.first_suggestion_at is null and r.sla_due < %(now)s
			and not exists (select 1 from `tabPayment` p where p.reference_doctype = 'Search Request'
				and p.reference_name = r.name and p.status = 'refund_pending')""",
		{"statuses": S.AWAITING_FIRST, "now": now_datetime()},
	)
