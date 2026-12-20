"""Tell the seeker about their دوّرلي request: in the app (realtime), by push
notification in the store apps, and on WhatsApp.

WhatsApp business messages need templates approved by Meta, and the app name
isn't decided yet (PRD open questions), so the template names live in App
Settings. With a template or WhatsApp not set up, the message is only logged.

GUESS: template body parameters, in order:
  paid        [fee, sla hours, request link]
  suggestion  [unit summary, request link]
  refunded    [fee]
"""

import frappe
from frappe.utils import fmt_money, get_url

from aqar import settings
from aqar.messaging import push, whatsapp

REALTIME_EVENT = "aqar_request"
TEMPLATE_FIELDS = {
	"paid": "whatsapp_request_paid_template",
	"suggestion": "whatsapp_suggestion_template",
	"refunded": "whatsapp_refund_template",
}


def enqueue(req, event: str, suggestion: str | None = None):
	user = frappe.db.get_value("App User", req.seeker, "user")
	if user:
		frappe.publish_realtime(
			REALTIME_EVENT,
			{"request": req.name, "event": event, "status": req.status},
			user=user,
			after_commit=True,
		)
	frappe.enqueue(
		"aqar.dawarly.notify.send",
		queue="short",
		enqueue_after_commit=True,
		request=req.name,
		event=event,
		suggestion=suggestion,
	)


def request_link(request: str) -> str:
	return get_url(f"/m/requests/{request}")


def unit_summary(unit: str | None, notes: str | None = None) -> str:
	if not unit:
		return (notes or "شقة من برّه التطبيق")[:120]
	u = frappe.db.get_value("Property Unit", unit, ["bedrooms", "district", "area_sqm"], as_dict=True) or {}
	parts = []
	if u.get("bedrooms"):
		parts.append(f"شقة {u['bedrooms']} أوض")
	if u.get("area_sqm"):
		parts.append(f"{int(u['area_sqm'])} متر")
	if u.get("district"):
		parts.append(f"في {u['district']}")
	return " ".join(parts) or "شقة جديدة"


def params_for(event: str, request: str, suggestion: str | None = None) -> list[str]:
	fee = fmt_money(settings.get("seeker_fee_egp"), precision=0) + " ج.م"
	if event == "paid":
		return [fee, str(settings.get("sla_hours")), request_link(request)]
	if event == "suggestion":
		s = (
			frappe.db.get_value("Request Suggestion", suggestion, ["unit", "external_notes"], as_dict=True)
			or {}
		)
		return [unit_summary(s.get("unit"), s.get("external_notes")), request_link(request)]
	if event == "refunded":
		return [fee]
	raise ValueError(event)


def push_text(event: str, params: list[str]) -> tuple[str, str]:
	"""Title and body of the push notification (same facts as the WhatsApp template)."""
	if event == "paid":
		return "وصلنا طلبك", f"فريقنا بيدوّرلك دلوقتي، وهتوصلك ترشيحات خلال {params[1]} ساعة."
	if event == "suggestion":
		return "ترشيح جديد لطلبك", params[0]
	if event == "refunded":
		return "رجّعنالك فلوسك", f"رجّعنالك {params[0]}، رسوم طلب دوّرلي."
	raise ValueError(event)


def send(request: str, event: str, suggestion: str | None = None):
	"""Background job: push to the seeker's phones, then the WhatsApp template, if one is set."""
	seeker = frappe.db.get_value("Search Request", request, "seeker")
	phone = frappe.db.get_value("App User", seeker, "phone") if seeker else None
	template = frappe.get_cached_doc("App Settings").get(TEMPLATE_FIELDS[event])
	params = params_for(event, request, suggestion)
	if seeker:
		try:
			push.send(seeker, *push_text(event, params), route=f"/requests/{request}")
		except Exception:  # noqa: BLE001 -- push is a bonus; WhatsApp still goes out
			frappe.log_error(
				title=f"دوّرلي push {event} failed", reference_doctype="Search Request", reference_name=request
			)
	if not (phone and template):
		frappe.logger("aqar").info(f"دوّرلي {event} for {request}: no WhatsApp template, not sent ({params})")
		return None
	try:
		return whatsapp.send_template(phone, template, params)
	except whatsapp.WhatsAppNotConfigured:
		frappe.logger("aqar").info(f"دوّرلي {event} for {request}: WhatsApp not configured")
	except Exception:  # noqa: BLE001 -- a lost notification must not break anything else
		frappe.log_error(
			title=f"دوّرلي WhatsApp {event} failed", reference_doctype="Search Request", reference_name=request
		)
	return None
