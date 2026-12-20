"""دوّرلي (Phase 5): request API, payments (test gateway + Paymob webhook), the status
machine as the controller enforces it, suggestions, SLA refunds, matching and deals."""

from typing import ClassVar
from unittest.mock import patch

import frappe
from frappe.utils import add_days, add_to_date, now_datetime, today

from aqar.api import payment as payment_api
from aqar.api import request as api
from aqar.dawarly import matching, notify, service, tasks
from aqar.dawarly.status import OPEN
from aqar.payments import paymob
from aqar.payments import service as payments
from aqar.payments.tests.test_paymob import sign, transaction
from aqar.tests.search_fixtures import NEW_CAIRO, ZAYED, SearchTestCase

HMAC_SECRET = "test-hmac-secret"

FORM = {
	"purpose": "rent",
	"districts": ["التجمع الخامس"],
	"budget_max": 15000,
	"bedrooms_min": 3,
	"raw_text": "عايز شقة 3 أوض في التجمع تحت 15 ألف",
	"summary": "شقة 3 أوض للإيجار في التجمع الخامس",
}


class DawarlyTestCase(SearchTestCase):
	def setUp(self):
		super().setUp()
		self.settings({"payment_gateway": "test", "seeker_fee_egp": 150, "sla_hours": 48})
		patch.object(payments, "test_payments_allowed", return_value=True).start()
		self.seeker = self.user("seeker", "سارة محمد")
		for key in (f"aqar:dawarly_create:{self.seeker.name}",):
			frappe.cache.delete(frappe.cache.make_key(key))
		frappe.local.flags.pop("aqar_unit_match", None)
		# Only this test's requests are open (rolled back with the savepoint).
		frappe.db.sql("update `tabSearch Request` set status = 'closed_lost' where status in %s", (OPEN,))

	def settings(self, values: dict):
		for k, v in values.items():
			frappe.db.set_single_value("App Settings", k, v)
		frappe.clear_document_cache("App Settings", "App Settings")

	def as_seeker(self, who=None):
		frappe.set_user((who or self.seeker).user)

	def create(self, **kw):
		self.as_seeker()
		out = api.create(**{**FORM, **kw})
		frappe.set_user("Administrator")
		return out

	def paid_request(self, **kw):
		out = self.create(**kw)
		self.as_seeker()
		payment_api.test_complete(out["payment"]["name"], "paid")
		frappe.set_user("Administrator")
		return frappe.get_doc("Search Request", out["name"])

	def enqueued(self, method):
		return [c for c in self.enqueue.call_args_list if c.args and c.args[0] == method]


class TestCreate(DawarlyTestCase):
	def test_create_gives_test_checkout(self):
		out = self.create()
		self.assertEqual(out["status"], "new")
		self.assertEqual(out["districts"], ["التجمع الخامس"])
		self.assertEqual(out["payment"]["status"], "pending")
		self.assertEqual(out["payment"]["amount"], 150)
		self.assertEqual(out["payment"]["checkout_url"], f"/m/pay/test/{out['payment']['name']}")
		req = frappe.get_doc("Search Request", out["name"])
		self.assertEqual(
			(req.seeker, req.payment, req.fee_paid), (self.seeker.name, out["payment"]["name"], 0)
		)

	def test_requires_login(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			api.create(**FORM)

	def test_validation(self):
		self.as_seeker()
		bad = [
			{"purpose": "lease"},
			{"districts": []},
			{"districts": "  "},
			{"budget_max": None},
			{"budget_min": 20000, "budget_max": 10000},
			{"bedrooms_min": -1},
			{"move_in_by": add_days(today(), -1)},
			{"move_in_by": add_days(today(), 400)},
			{"raw_text": "x" * 1001},
		]
		for change in bad:
			with self.subTest(change=change), self.assertRaises(frappe.ValidationError):
				api.create(**{**FORM, **change})

	def test_districts_as_text_and_arabic_digits(self):
		out = self.create(districts="التجمع الخامس, الرحاب", budget_max="١٥٠٠٠")
		self.assertEqual(out["districts"], ["التجمع الخامس", "الرحاب"])
		self.assertEqual(out["budget_max"], 15000)

	def test_unpaid_cap(self):
		for _ in range(api.MAX_UNPAID):
			self.create()
		self.as_seeker()
		with self.assertRaises(frappe.ValidationError):
			api.create(**FORM)

	def test_no_gateway_available(self):
		patch.object(payments, "test_payments_allowed", return_value=False).start()
		self.as_seeker()
		with self.assertRaises(payments.PaymentsUnavailable):
			api.create(**FORM)
		self.settings({"payment_gateway": "paymob"})  # no keys
		with self.assertRaises(payments.PaymentsUnavailable):
			api.create(**FORM)

	def test_audio_must_be_mine(self):
		self.as_seeker()
		with self.assertRaises(frappe.ValidationError):
			api.create(**FORM, audio_url="/private/files/someone-else.webm")

	def test_others_cant_see_it(self):
		out = self.create()
		other = self.user("seeker")
		self.as_seeker(other)
		with self.assertRaises(frappe.DoesNotExistError):
			api.get(out["name"])
		with self.assertRaises(frappe.DoesNotExistError):
			payment_api.status(out["payment"]["name"])
		with self.assertRaises(frappe.DoesNotExistError):
			payment_api.test_complete(out["payment"]["name"], "paid")

	def test_cancel_unpaid_only(self):
		out = self.create()
		self.as_seeker()
		self.assertEqual(api.cancel(out["name"])["status"], "closed_lost")
		req = self.paid_request()
		self.as_seeker()
		with self.assertRaises(frappe.ValidationError):
			api.cancel(req.name)


class TestTestGateway(DawarlyTestCase):
	def test_paid_starts_the_request(self):
		req = self.paid_request()
		self.assertEqual(req.status, "paid")
		self.assertTrue(req.fee_paid)
		self.assertTrue(req.sla_due)
		pay = frappe.get_doc("Payment", req.payment)
		self.assertEqual(pay.status, "paid")
		self.assertTrue(pay.gateway_ref.startswith("test-"))
		self.assertEqual(len(self.enqueued("aqar.dawarly.matching.match_request")), 1)
		self.assertEqual([c.kwargs["event"] for c in self.enqueued("aqar.dawarly.notify.send")], ["paid"])

	def test_declined_then_retry(self):
		out = self.create()
		self.as_seeker()
		declined = payment_api.test_complete(out["payment"]["name"], "failed")
		self.assertEqual(declined["status"], "failed")
		self.assertIsNone(declined["checkout_url"])
		again = api.pay(out["name"])
		self.assertNotEqual(again["payment"]["name"], out["payment"]["name"])
		self.assertEqual(again["payment"]["status"], "pending")
		# Paying again for a pending payment reuses it.
		self.assertEqual(api.pay(out["name"])["payment"]["name"], again["payment"]["name"])

	def test_test_gateway_locked_outside_dev(self):
		out = self.create()
		patch.object(payments, "test_payments_allowed", return_value=False).start()
		self.as_seeker()
		with self.assertRaises(frappe.PermissionError):
			payment_api.test_complete(out["payment"]["name"], "paid")


class TestWebhook(DawarlyTestCase):
	def setUp(self):
		super().setUp()
		cfg = paymob.Config("https://accept.paymob.com", "sk", "pk", HMAC_SECRET, [1])
		patch.object(payments, "paymob_config", return_value=cfg).start()
		self.settings({"payment_gateway": "paymob"})
		patch.object(payments, "test_payments_allowed", return_value=False).start()
		self.as_seeker()
		self.out = api.create(**FORM)
		frappe.set_user("Guest")
		self.pay_name = self.out["payment"]["name"]

	def call(self, obj, signature=None, type_="TRANSACTION"):
		frappe.local.form_dict = frappe._dict(
			{"type": type_, "obj": obj, "hmac": signature or sign(obj, HMAC_SECRET)}
		)
		frappe.local.response = frappe._dict()
		return payment_api.webhook()

	def tx(self, **kw):
		return transaction(order={"id": 99, "merchant_order_id": self.pay_name}, **kw)

	def status(self):
		return frappe.db.get_value("Payment", self.pay_name, "status")

	def test_paymob_checkout_is_queued(self):
		self.assertIsNone(self.out["payment"]["checkout_url"])
		jobs = self.enqueued("aqar.payments.service.checkout_job")
		self.assertEqual(len(jobs), 1)
		self.assertEqual(jobs[0].kwargs["payment"], self.pay_name)

	def test_paid(self):
		self.assertEqual(self.call(self.tx()), {"ok": True, "result": "paid"})
		self.assertEqual(self.status(), "paid")
		self.assertEqual(frappe.db.get_value("Payment", self.pay_name, "gateway_ref"), "192036465")
		self.assertEqual(frappe.db.get_value("Search Request", self.out["name"], "status"), "paid")
		# Paymob retries: nothing happens twice.
		self.assertEqual(self.call(self.tx())["result"], "duplicate")
		self.assertEqual(len(self.enqueued("aqar.dawarly.matching.match_request")), 1)

	def test_bad_signature(self):
		obj = self.tx()
		self.assertEqual(self.call(obj, signature="00" * 64), {"ok": False})
		self.assertEqual(frappe.local.response.http_status_code, 401)
		self.assertEqual(self.status(), "pending")

	def test_wrong_amount_is_rejected(self):
		obj = self.tx(amount_cents=100)
		self.assertEqual(self.call(obj)["result"], "rejected")
		self.assertEqual(self.status(), "pending")

	def test_unknown_reference(self):
		obj = transaction(order={"id": 1, "merchant_order_id": "nope"})
		self.assertEqual(self.call(obj)["result"], "rejected")

	def test_declined_and_pending(self):
		self.assertEqual(self.call(self.tx(pending=True, success=False))["result"], "pending")
		self.assertEqual(self.status(), "pending")
		self.assertEqual(self.call(self.tx(success=False))["result"], "failed")
		self.assertEqual(self.status(), "failed")
		# A late success after a decline still counts.
		self.assertEqual(self.call(self.tx())["result"], "paid")

	def test_refund_callback(self):
		self.call(self.tx())
		self.assertEqual(self.call(self.tx(id=555, is_refund=True))["result"], "refunded")
		self.assertEqual(self.status(), "refunded")
		self.assertEqual(frappe.db.get_value("Search Request", self.out["name"], "status"), "refunded")

	def test_checkout_job(self):
		with patch.object(
			paymob,
			"create_intention",
			return_value={
				"id": "777",
				"client_secret": "csk",
				"checkout_url": "https://accept.paymob.com/unifiedcheckout/?x",
			},
		) as create:
			payments.checkout_job(self.pay_name, "/m/requests/x?paid=1", "fee")
		payload = create.call_args.args[1]
		self.assertEqual((payload["amount"], payload["special_reference"]), (15000, self.pay_name))
		self.assertTrue(payload["notification_url"].endswith("/api/method/aqar.api.payment.webhook"))
		doc = frappe.get_doc("Payment", self.pay_name)
		self.assertEqual((doc.gateway_order_id, doc.status), ("777", "pending"))
		self.assertTrue(doc.checkout_url.startswith("https://accept.paymob.com/"))

	def test_checkout_job_failure(self):
		with patch.object(paymob, "create_intention", side_effect=paymob.PaymobError("boom")):
			payments.checkout_job(self.pay_name, "/m/requests/x", "fee")
		self.assertEqual(self.status(), "failed")
		frappe.set_user(self.seeker.user)
		self.assertTrue(payment_api.status(self.pay_name)["error"])

	def test_refund_job(self):
		self.call(self.tx())
		frappe.set_user("Administrator")
		service.refund_request(self.out["name"], "test")
		self.assertEqual(self.status(), "refund_pending")
		with patch.object(paymob, "refund", return_value={"success": True, "pending": False}) as refund:
			payments.refund_job(self.pay_name)
		self.assertEqual(refund.call_args.args[1:], ("192036465", 15000))
		self.assertEqual(self.status(), "refunded")
		self.assertEqual(frappe.db.get_value("Search Request", self.out["name"], "status"), "refunded")


class TestStatusRules(DawarlyTestCase):
	def drag(self, req, status, **values):
		"""What a Kanban drag or a Desk edit does: a plain save."""
		req.reload()
		req.update(values)
		req.status = status
		req.save()

	def test_cant_fake_payment_or_win(self):
		out = self.create()
		req = frappe.get_doc("Search Request", out["name"])
		for status in ("paid", "searching"):
			with self.subTest(status=status), self.assertRaises(frappe.ValidationError):
				self.drag(req, status)
		req = self.paid_request()
		for status in ("closed_won", "refunded", "new"):
			with self.subTest(status=status), self.assertRaises(frappe.ValidationError):
				self.drag(req, status)

	def test_lost_needs_reason(self):
		req = self.paid_request()
		with self.assertRaises(frappe.ValidationError):
			self.drag(req, "closed_lost")
		self.drag(req, "closed_lost", closed_reason="العميل لقى شقة لوحده")
		self.assertEqual(req.status, "closed_lost")
		with self.assertRaises(frappe.ValidationError):
			self.drag(req, "searching")

	def test_assigning_starts_search(self):
		req = self.paid_request()
		req.assigned_to = "Administrator"
		req.save()
		self.assertEqual(req.status, "searching")


class TestSuggestions(DawarlyTestCase):
	def setUp(self):
		super().setUp()
		self.u = self.unit_with_listing()
		self.req = self.paid_request()

	def unit_with_listing(self, where=NEW_CAIRO, price=14000, **kw):
		u = self.unit(where, **kw)
		self.live(u, price=price)
		return u

	def suggest(self, status="sent", unit=None):
		return frappe.get_doc(
			{
				"doctype": "Request Suggestion",
				"request": self.req.name,
				"unit": (unit or self.u).name,
				"status": status,
			}
		).insert()

	def test_proposed_is_hidden(self):
		self.suggest("proposed")
		self.as_seeker()
		self.assertEqual(api.get(self.req.name)["suggestions"], [])
		self.req.reload()
		self.assertEqual(self.req.status, "paid")
		self.assertFalse(self.req.first_suggestion_at)

	def test_sent_shortlists_and_notifies(self):
		s = self.suggest()
		self.req.reload()
		self.assertEqual(self.req.status, "shortlisted")
		self.assertTrue(self.req.first_suggestion_at)
		self.assertTrue(s.sent_at)
		events = [c.kwargs for c in self.enqueued("aqar.dawarly.notify.send")]
		self.assertEqual(events[-1]["event"], "suggestion")
		self.assertEqual(events[-1]["suggestion"], s.name)
		self.as_seeker()
		out = api.get(self.req.name)
		self.assertEqual(len(out["suggestions"]), 1)
		self.assertEqual(out["suggestions"][0]["card"]["name"], self.u.name)

	def test_ops_send_proposed(self):
		p = self.suggest("proposed")
		out = api.ops_send_suggestions(self.req.name)
		self.assertEqual(out["sent"], [p.name])
		self.assertEqual(frappe.db.get_value("Request Suggestion", p.name, "status"), "sent")
		self.as_seeker()
		with self.assertRaises(frappe.PermissionError):
			api.ops_send_suggestions(self.req.name)

	def test_no_duplicates_and_only_open_requests(self):
		self.suggest()
		with self.assertRaises(frappe.ValidationError):
			self.suggest()
		unpaid = self.create()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{"doctype": "Request Suggestion", "request": unpaid["name"], "unit": self.u.name}
			).insert()

	def test_accept_moves_to_viewing(self):
		s = self.suggest()
		self.as_seeker()
		out = api.respond(s.name, "accept", "عايز أعاينها يوم الجمعة")
		self.assertEqual(out["status"], "viewing")
		self.assertEqual(out["suggestions"][0]["status"], "accepted")
		self.assertEqual(out["suggestions"][0]["seeker_note"], "عايز أعاينها يوم الجمعة")
		with self.assertRaises(frappe.ValidationError):
			api.respond(s.name, "reject")

	def test_reject_keeps_shortlisted(self):
		s = self.suggest()
		self.as_seeker()
		out = api.respond(s.name, "reject")
		self.assertEqual(out["status"], "shortlisted")
		with self.assertRaises(frappe.ValidationError):
			api.respond(s.name, "maybe")

	def test_cant_respond_to_proposed_or_others(self):
		p = self.suggest("proposed")
		self.as_seeker()
		with self.assertRaises(frappe.DoesNotExistError):
			api.respond(p.name, "accept")
		frappe.set_user("Administrator")
		s = self.suggest(unit=self.unit_with_listing())
		self.as_seeker(self.user("seeker"))
		with self.assertRaises(frappe.DoesNotExistError):
			api.respond(s.name, "accept")


class TestSla(DawarlyTestCase):
	def overdue(self, req, hours=1):
		frappe.db.set_value("Search Request", req.name, "sla_due", add_to_date(now_datetime(), hours=-hours))

	def test_overdue_is_refunded(self):
		req = self.paid_request()
		fresh = self.paid_request()
		self.overdue(req)
		# The job commits per request; keep the test's savepoint alive.
		with patch.object(frappe.db, "commit"), patch.object(frappe.db, "rollback"):
			tasks.check_sla()
		self.assertEqual(frappe.db.get_value("Payment", req.payment, "status"), "refund_pending")
		self.assertEqual(frappe.db.get_value("Payment", fresh.payment, "status"), "paid")
		payments.refund_job(req.payment)  # test gateway: refunds at once
		req.reload()
		self.assertEqual(req.status, "refunded")
		self.assertEqual(req.closed_reason, tasks.SLA_REASON)
		self.assertIn("refunded", [c.kwargs["event"] for c in self.enqueued("aqar.dawarly.notify.send")])
		# Not picked twice.
		self.assertNotIn(req.name, service.overdue_requests())

	def test_suggestion_stops_the_clock(self):
		req = self.paid_request()
		u = self.unit()
		self.live(u)
		frappe.get_doc({"doctype": "Request Suggestion", "request": req.name, "unit": u.name}).insert()
		self.overdue(req)
		self.assertNotIn(req.name, service.overdue_requests())

	def test_extend_once(self):
		req = self.paid_request()
		self.as_seeker()
		self.assertTrue(api.get(req.name)["can_extend"])
		before = frappe.utils.get_datetime(req.sla_due)
		out = api.extend(req.name)
		self.assertGreater(frappe.utils.get_datetime(out["sla_due"]), before)
		self.assertFalse(out["can_extend"])
		with self.assertRaises(frappe.ValidationError):
			api.extend(req.name)

	def test_ops_refund(self):
		req = self.paid_request()
		with self.assertRaises(frappe.ValidationError):
			api.ops_refund(req.name, " ")
		api.ops_refund(req.name, "العميل طلب")
		payments.refund_job(req.payment)
		self.assertEqual(frappe.db.get_value("Search Request", req.name, "status"), "refunded")
		with self.assertRaises(frappe.ValidationError):
			api.ops_refund(req.name, "تاني")
		self.as_seeker()
		with self.assertRaises(frappe.PermissionError):
			api.ops_refund(req.name, "x")


class TestMatching(DawarlyTestCase):
	REQ: ClassVar[dict] = {
		"purpose": "rent",
		"districts": '["التجمع الخامس"]',
		"budget_max": 15000,
		"bedrooms_min": 3,
	}

	def doc(self, **kw):
		base = {"purposes": ["rent"], "district": "التجمع الخامس", "bedrooms": 3, "rent_price": 15000}
		return {**base, **kw}

	def test_unit_matches(self):
		self.assertTrue(matching.unit_matches(self.REQ, self.doc()))
		self.assertTrue(matching.unit_matches(self.REQ, self.doc(rent_price=16500)))  # within 10%
		self.assertFalse(matching.unit_matches(self.REQ, self.doc(rent_price=16600)))
		self.assertFalse(matching.unit_matches(self.REQ, self.doc(purposes=["sale"], sale_price=1)))
		self.assertFalse(matching.unit_matches(self.REQ, self.doc(district="الرحاب")))
		self.assertFalse(matching.unit_matches(self.REQ, self.doc(bedrooms=2)))
		self.assertTrue(matching.unit_matches({**self.REQ, "districts": None}, self.doc(district="الرحاب")))

	def test_match_request_proposes_live_units(self):
		good = self.unit(NEW_CAIRO)
		self.live(good, price=14000)
		pricey = self.unit(NEW_CAIRO)
		self.live(pricey, price=30000)
		far = self.unit(ZAYED, district="الشيخ زايد")
		self.live(far, price=10000)
		req = self.paid_request()
		self.assertEqual(matching.match_request(req.name), [good.name])
		self.assertEqual(matching.match_request(req.name), [])  # not twice
		row = frappe.get_all("Request Suggestion", filters={"request": req.name}, fields=["status", "source"])
		self.assertEqual([(r.status, r.source) for r in row], [("proposed", "auto")])

	def test_new_live_listing_matches_open_requests(self):
		req = self.paid_request()
		closed = self.paid_request()
		closed.closed_reason = "x"
		closed.status = "closed_lost"
		closed.save()
		frappe.local.flags.pop("aqar_unit_match", None)
		self.enqueue.reset_mock()
		u = self.unit(NEW_CAIRO)
		self.live(u, price=14000)
		jobs = self.enqueued("aqar.dawarly.matching.match_unit")
		self.assertEqual([j.kwargs["unit"] for j in jobs], [u.name])
		self.assertEqual(matching.match_unit(u.name), [req.name])

	def test_no_job_without_open_requests(self):
		u = self.unit(NEW_CAIRO)
		self.live(u)
		self.assertEqual(self.enqueued("aqar.dawarly.matching.match_unit"), [])


class TestDeal(DawarlyTestCase):
	def test_deal_closes_request_with_commission(self):
		req = self.paid_request()
		u = self.unit()
		self.live(u)
		frappe.get_doc({"doctype": "Request Suggestion", "request": req.name, "unit": u.name}).insert()
		deal = frappe.get_doc(
			{"doctype": "Deal", "request": req.name, "unit": u.name, "final_price": 14000}
		).insert()
		self.assertEqual(deal.purpose, "rent")
		self.assertEqual((deal.commission_egp, deal.fee_credit_egp), (6850, 150))
		self.assertEqual(frappe.db.get_value("Search Request", req.name, "status"), "closed_won")
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Deal", "request": req.name, "final_price": 1}).insert()

	def test_manual_commission_kept_and_unpaid_request_refused(self):
		req = self.paid_request(purpose="sale", budget_max=3_000_000)
		deal = frappe.get_doc(
			{"doctype": "Deal", "request": req.name, "final_price": 2_900_000, "commission_egp": 40000}
		).insert()
		self.assertEqual(deal.commission_egp, 40000)
		unpaid = self.create()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": "Deal", "request": unpaid["name"], "final_price": 1000}).insert()


class TestNotify(DawarlyTestCase):
	def test_params_and_send(self):
		req = self.paid_request()
		self.assertEqual(notify.params_for("paid", req.name)[1], "48")
		self.assertTrue(notify.params_for("paid", req.name)[2].endswith(f"/m/requests/{req.name}"))
		self.assertIsNone(notify.send(req.name, "paid"))  # no template: logged only
		self.settings({"whatsapp_request_paid_template": "dawarly_paid"})
		with patch("aqar.messaging.whatsapp.send_template", return_value="wamid.1") as send:
			self.assertEqual(notify.send(req.name, "paid"), "wamid.1")
		self.assertEqual(send.call_args.args[:2], (self.seeker.phone, "dawarly_paid"))

	def test_unit_summary(self):
		u = self.unit(bedrooms=3, area_sqm=150)
		self.assertEqual(notify.unit_summary(u.name), "شقة 3 أوض 150 متر في التجمع الخامس")
		self.assertEqual(notify.unit_summary(None, "شقة من سمسار"), "شقة من سمسار")


class TestKanban(DawarlyTestCase):
	def test_board_exists(self):
		board = frappe.get_doc("Kanban Board", "دوّرلي")
		self.assertEqual(board.reference_doctype, "Search Request")
		self.assertEqual(board.field_name, "status")
		self.assertEqual([c.column_name for c in board.columns][:3], ["new", "paid", "searching"])
