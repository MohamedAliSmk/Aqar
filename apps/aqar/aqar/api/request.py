"""دوّرلي requests for the seeker app (PRD FR-3, screens 8 and 9), plus ops actions.

  info()             fee and SLA hours for the request screen
  create(...)        needs -> Search Request + payment link
  pay(name)          a new payment link for an unpaid request (after a failed try)
  get(name)          one request, its payment and the suggestions ops sent
  mine()             my requests
  respond(suggestion, action, note)  accept / reject a suggestion
  extend(name)       wait longer instead of the automatic refund
  cancel(name)       drop an unpaid request
  ops_refund(name, reason)            ops: refund the fee
  ops_send_suggestions(name, suggestions)  ops: show proposed suggestions to the seeker

Voice requests: the app sends the voice note to search.parse_query (the same
job the search box uses), shows the filled form, and then calls create() with
the fields plus the transcript as raw_text and the audio_url.
"""

import frappe
from frappe import _
from frappe.utils import add_days, getdate, today

from aqar import settings
from aqar.api.auth import _require_app_user
from aqar.dawarly import service
from aqar.dawarly import status as S
from aqar.listings import fields as F
from aqar.media import storage
from aqar.payments import service as payments
from aqar.permissions import is_staff
from aqar.search import documents
from aqar.utils import limits

MAX_TEXT = 1000
MAX_DISTRICTS = 10
MAX_UNPAID = 3
CREATES_PER_HOUR = 5
MOVE_IN_MAX_DAYS = 366
SUGGESTION_ACTIONS = ("accept", "reject")


def _bad(message: str):
	frappe.throw(message, frappe.ValidationError)


def _number(value, label: str, hi: float, as_int: bool = False):
	if value in (None, ""):
		return None
	if isinstance(value, bool):
		_bad(_("رقم مش صحيح في {0}.").format(label))
	try:
		num = float(str(value).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))
	except ValueError:
		_bad(_("رقم مش صحيح في {0}.").format(label))
	if not 0 <= num <= hi:
		_bad(_("رقم مش منطقي في {0}.").format(label))
	return int(num) if as_int else num


def clean(data: dict) -> dict:
	"""Validate the request form. Returns Search Request fields."""
	purpose = data.get("purpose")
	if purpose not in F.PURPOSES:
		_bad(_("اختار إيجار ولا شراء."))
	districts = data.get("districts")
	if isinstance(districts, str):
		districts = (
			frappe.parse_json(districts) if districts.strip().startswith("[") else districts.split(",")
		)
	if not isinstance(districts, list):
		_bad(_("اكتب المنطقة اللي عايز تسكن فيها."))
	districts = list(dict.fromkeys(" ".join(str(d).split())[:140] for d in districts if str(d).strip()))
	if not districts:
		_bad(_("اكتب المنطقة اللي عايز تسكن فيها."))
	if len(districts) > MAX_DISTRICTS:
		_bad(_("اختار {0} مناطق بالكتير.").format(MAX_DISTRICTS))

	price_hi = F.NUMBER_FIELDS["price_egp"][1]
	budget_min = _number(data.get("budget_min"), _("الميزانية"), price_hi)
	budget_max = _number(data.get("budget_max"), _("الميزانية"), price_hi)
	if not budget_max:
		_bad(_("اكتب أقصى ميزانية."))
	if budget_min and budget_min > budget_max:
		_bad(_("أقل ميزانية أكبر من أقصى ميزانية."))
	bedrooms = _number(data.get("bedrooms_min"), _("الأوض"), F.NUMBER_FIELDS["bedrooms"][1], as_int=True)

	move_in = data.get("move_in_by") or None
	if move_in:
		try:
			move_in = getdate(move_in)
		except Exception:  # noqa: BLE001
			_bad(_("تاريخ النقل مش صحيح."))
		if move_in < getdate(today()) or move_in > getdate(add_days(today(), MOVE_IN_MAX_DAYS)):
			_bad(_("تاريخ النقل لازم يكون خلال سنة من النهارده."))

	raw_text = " ".join(str(data.get("raw_text") or "").split())
	if len(raw_text) > MAX_TEXT:
		_bad(_("الكلام طويل. اختصره لـ {0} حرف.").format(MAX_TEXT))
	summary = " ".join(str(data.get("summary") or "").split())[:200]
	return {
		"purpose": purpose,
		"districts": frappe.as_json(districts, indent=None),
		"budget_min": budget_min,
		"budget_max": budget_max,
		"bedrooms_min": bedrooms,
		"move_in_by": move_in,
		"raw_text": raw_text or None,
		"summary": summary or None,
	}


def _mine(name: str):
	"""The caller's request, or a not-found error (also for other people's requests)."""
	me = _require_app_user()
	req = (
		frappe.get_doc("Search Request", name) if name and frappe.db.exists("Search Request", name) else None
	)
	if not req or req.seeker != me:
		frappe.throw(_("الطلب ده مش موجود."), frappe.DoesNotExistError)
	return req


def _payment_state(req) -> dict | None:
	if not req.payment:
		return None
	return payments.state(frappe.get_doc("Payment", req.payment))


def suggestions_for(request: str) -> list[dict]:
	from aqar.aqar.doctype.request_suggestion.request_suggestion import VISIBLE

	rows = frappe.get_all(
		"Request Suggestion",
		filters={"request": request, "status": ["in", VISIBLE]},
		fields=["name", "unit", "listing", "status", "external_notes", "seeker_note", "sent_at"],
		order_by="sent_at desc",
		ignore_permissions=True,
	)
	out = []
	for r in rows:
		card = None
		if r.unit:
			doc = documents.unit_document(r.unit)
			if doc:
				from aqar.api.search import card as to_card

				card = to_card(doc)
		out.append(
			{
				"name": r.name,
				"status": r.status,
				"unit": r.unit,
				"card": card,
				"available": bool(card),
				"notes": r.external_notes,
				"seeker_note": r.seeker_note,
				"sent_at": r.sent_at,
			}
		)
	return out


def serialize(req, with_suggestions: bool = False) -> dict:
	out = {
		"name": req.name,
		"status": req.status,
		"status_label": S.LABELS_AR.get(req.status, req.status),
		"purpose": req.purpose,
		"districts": frappe.parse_json(req.districts) if req.districts else [],
		"budget_min": req.budget_min,
		"budget_max": req.budget_max,
		"bedrooms_min": req.bedrooms_min,
		"move_in_by": req.move_in_by,
		"summary": req.summary,
		"fee_paid": bool(req.fee_paid),
		"fee_egp": float(settings.get("seeker_fee_egp")),
		"sla_due": req.sla_due,
		"first_suggestion_at": req.first_suggestion_at,
		"can_extend": service.can_extend(req),
		"refund_pending": bool(req.payment)
		and frappe.db.get_value("Payment", req.payment, "status") == "refund_pending",
		"payment": _payment_state(req),
		"creation": req.creation,
	}
	if with_suggestions:
		out["suggestions"] = suggestions_for(req.name)
	else:
		out["suggestions_count"] = frappe.db.count(
			"Request Suggestion", {"request": req.name, "status": ["!=", "proposed"]}
		)
	return out


@frappe.whitelist(methods=["GET"])
def info() -> dict:
	"""The fee and SLA the request screen shows."""
	_require_app_user()
	return {"fee_egp": float(settings.get("seeker_fee_egp")), "sla_hours": int(settings.get("sla_hours"))}


@frappe.whitelist(methods=["POST"])
def create(
	purpose=None,
	districts=None,
	budget_min=None,
	budget_max=None,
	bedrooms_min=None,
	move_in_by=None,
	raw_text=None,
	summary=None,
	audio_url=None,
) -> dict:
	"""Create a دوّرلي request and start paying its seriousness fee.

	Returns the request with `payment`: open payment.checkout_url when it's set;
	with Paymob the link arrives a moment later (poll get(), or listen to
	socket.io `aqar_payment`).
	"""
	me = _require_app_user()
	fields = clean(dict(locals()))
	if audio_url:
		if not storage.owned_by(audio_url, me, frappe.session.user):
			_bad(_("ملف الصوت مش موجود."))
		fields["audio_file"] = audio_url
	if frappe.db.count("Search Request", {"seeker": me, "status": "new"}) >= MAX_UNPAID:
		_bad(_("عندك {0} طلبات لسه مدفعتش رسومها. كمّل واحد منهم أو الغيه الأول.").format(MAX_UNPAID))
	limits.hit(f"aqar:dawarly_create:{me}", CREATES_PER_HOUR)
	req = service.create_request(me, fields)
	return serialize(req)


@frappe.whitelist(methods=["POST"])
def pay(name: str) -> dict:
	req = _mine(name)
	if req.status != "new":
		_bad(_("الطلب ده مدفوع خلاص."))
	service.start_payment(req)
	req.reload()
	return serialize(req)


@frappe.whitelist(methods=["GET"])
def get(name: str) -> dict:
	return serialize(_mine(name), with_suggestions=True)


@frappe.whitelist(methods=["GET"])
def mine() -> dict:
	me = _require_app_user()
	names = frappe.get_all(
		"Search Request",
		filters={"seeker": me},
		pluck="name",
		order_by="creation desc",
		limit=50,
		ignore_permissions=True,
	)
	return {"requests": [serialize(frappe.get_doc("Search Request", n)) for n in names]}


@frappe.whitelist(methods=["POST"])
def respond(suggestion: str, action: str, note: str | None = None) -> dict:
	if action not in SUGGESTION_ACTIONS:
		_bad(_("اختار قبول أو رفض."))
	row = (
		frappe.db.get_value("Request Suggestion", suggestion, ["request", "status"], as_dict=True)
		if suggestion
		else None
	)
	if not row or row.status == "proposed":
		frappe.throw(_("الترشيح ده مش موجود."), frappe.DoesNotExistError)
	req = _mine(row.request)
	if not S.is_open(req.status):
		_bad(_("الطلب ده اتقفل."))
	if row.status not in ("sent", "viewed"):
		_bad(_("إنت رديت على الترشيح ده قبل كده."))
	note = " ".join(str(note or "").split())[:500]
	service.respond(frappe.get_doc("Request Suggestion", suggestion), action, note)
	return get(req.name)


@frappe.whitelist(methods=["POST"])
def extend(name: str) -> dict:
	service.extend_sla(_mine(name))
	return get(name)


@frappe.whitelist(methods=["POST"])
def cancel(name: str) -> dict:
	req = _mine(name)
	if req.status != "new":
		_bad(_("الطلب ده مدفوع. كلّمنا لو عايز تلغيه."))
	service.set_status(req, "closed_lost", closed_reason="Seeker cancelled before paying")
	return serialize(req)


# --- ops (Desk buttons) -----------------------------------------------------


def _require_staff():
	if not is_staff():
		frappe.throw(_("Not permitted"), frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def ops_refund(name: str, reason: str) -> dict:
	_require_staff()
	reason = " ".join(str(reason or "").split())
	if not reason:
		_bad(_("Write the refund reason"))
	service.refund_request(name, reason)
	return {"name": name, "status": frappe.db.get_value("Search Request", name, "status")}


@frappe.whitelist(methods=["POST"])
def ops_send_suggestions(name: str, suggestions=None) -> dict:
	"""Show proposed suggestions to the seeker (all of them when `suggestions` is empty)."""
	_require_staff()
	if isinstance(suggestions, str):
		suggestions = frappe.parse_json(suggestions)
	filters = {"request": name, "status": "proposed"}
	if suggestions:
		filters["name"] = ["in", list(suggestions)]
	sent = []
	for s in frappe.get_all("Request Suggestion", filters=filters, pluck="name", order_by="creation asc"):
		doc = frappe.get_doc("Request Suggestion", s)
		doc.status = "sent"
		doc.save()
		sent.append(s)
	return {"sent": sent}
