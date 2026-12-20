"""Paymob pure helpers: HMAC, callback parsing, payloads. Plain unittest (no database)."""

import hashlib
import hmac
import unittest

from .. import paymob

SECRET = "hmac-secret"


def transaction(**kw):
	obj = {
		"id": 192036465,
		"pending": False,
		"amount_cents": 15000,
		"success": True,
		"is_auth": False,
		"is_capture": False,
		"is_standalone_payment": True,
		"is_voided": False,
		"is_refunded": False,
		"is_3d_secure": True,
		"integration_id": 4097558,
		"has_parent_transaction": False,
		"order": {"id": 217503754, "merchant_order_id": "pay-123"},
		"created_at": "2026-12-20T15:24:41.316000",
		"currency": "EGP",
		"error_occured": False,
		"owner": 302852,
		"source_data": {"type": "card", "pan": "2346", "sub_type": "MasterCard"},
	}
	obj.update(kw)
	return obj


def sign(obj, secret=SECRET):
	# Written out by hand (not with paymob.HMAC_FIELDS) so the test checks the order.
	msg = (
		f"{obj['amount_cents']}{obj['created_at']}{obj['currency']}{str(obj['error_occured']).lower()}"
		f"{str(obj['has_parent_transaction']).lower()}{obj['id']}{obj['integration_id']}"
		f"{str(obj['is_3d_secure']).lower()}{str(obj['is_auth']).lower()}{str(obj['is_capture']).lower()}"
		f"{str(obj['is_refunded']).lower()}{str(obj['is_standalone_payment']).lower()}"
		f"{str(obj['is_voided']).lower()}{obj['order']['id']}{obj['owner']}{str(obj['pending']).lower()}"
		f"{obj['source_data']['pan']}{obj['source_data']['sub_type']}{obj['source_data']['type']}"
		f"{str(obj['success']).lower()}"
	)
	return hmac.new(secret.encode(), msg.encode(), hashlib.sha512).hexdigest()


class TestHmac(unittest.TestCase):
	def test_matches_hand_built_signature(self):
		obj = transaction()
		self.assertEqual(paymob.callback_signature(obj, SECRET), sign(obj))
		self.assertTrue(paymob.verify_callback(obj, sign(obj), SECRET))
		self.assertTrue(paymob.verify_callback(obj, sign(obj).upper(), SECRET))

	def test_tampering_breaks_it(self):
		obj = transaction()
		good = sign(obj)
		for change in (
			{"amount_cents": 100},
			{"success": False},
			{"order": {"id": 1, "merchant_order_id": "x"}},
		):
			with self.subTest(change=change):
				self.assertFalse(paymob.verify_callback({**obj, **change}, good, SECRET))
		self.assertFalse(paymob.verify_callback(obj, good, "other-secret"))

	def test_missing_inputs(self):
		obj = transaction()
		self.assertFalse(paymob.verify_callback(obj, None, SECRET))
		self.assertFalse(paymob.verify_callback(obj, sign(obj), ""))
		self.assertFalse(paymob.verify_callback("nope", sign(obj), SECRET))

	def test_missing_nested_field_signs_as_empty(self):
		obj = transaction(source_data={"type": "wallet", "sub_type": "wallet"})
		with_empty_pan = transaction(source_data={"type": "wallet", "sub_type": "wallet", "pan": ""})
		self.assertEqual(paymob.callback_signature(obj, SECRET), sign(with_empty_pan))


class TestTransaction(unittest.TestCase):
	def test_outcomes(self):
		self.assertEqual(paymob.parse_transaction(transaction()).outcome, "paid")
		self.assertEqual(paymob.parse_transaction(transaction(success=False)).outcome, "failed")
		self.assertEqual(
			paymob.parse_transaction(transaction(pending=True, success=False)).outcome, "pending"
		)
		self.assertEqual(paymob.parse_transaction(transaction(is_refunded=True)).outcome, "refunded")
		self.assertEqual(paymob.parse_transaction(transaction(is_refund=True)).outcome, "refunded")
		self.assertEqual(paymob.parse_transaction(transaction(is_voided=True)).outcome, "refunded")

	def test_fields(self):
		tx = paymob.parse_transaction(transaction())
		self.assertEqual(
			(tx.id, tx.reference, tx.order_id, tx.amount_cents), ("192036465", "pay-123", "217503754", 15000)
		)
		tx = paymob.parse_transaction(
			transaction(order={"id": 5}, special_reference="pay-9", amount_cents="x")
		)
		self.assertEqual((tx.reference, tx.amount_cents), ("pay-9", 0))


class TestPayloads(unittest.TestCase):
	def test_intention(self):
		p = paymob.intention_payload(
			amount_egp=150,
			reference="pay-1",
			integration_ids=[11, 22],
			item_name="رسوم جدية دوّرلي",
			phone="+201001234567",
			first_name="",
			notification_url="https://x/api/method/aqar.api.payment.webhook",
			redirection_url="https://x/m/requests/r1",
		)
		self.assertEqual(p["amount"], 15000)
		self.assertEqual(p["items"][0]["amount"], 15000)
		self.assertEqual(p["payment_methods"], [11, 22])
		self.assertEqual(p["special_reference"], "pay-1")
		self.assertEqual(p["billing_data"]["first_name"], "NA")
		self.assertEqual(p["billing_data"]["phone_number"], "+201001234567")

	def test_checkout_url_and_ids(self):
		url = paymob.checkout_url("https://accept.paymob.com/", "egy_pk_test", "egy_csk_test")
		self.assertEqual(
			url, "https://accept.paymob.com/unifiedcheckout/?publicKey=egy_pk_test&clientSecret=egy_csk_test"
		)
		self.assertEqual(paymob.parse_integration_ids("123, 456،x,"), [123, 456])
		self.assertEqual(paymob.to_cents(150.005), 15000)
		self.assertEqual(paymob.to_cents(99.99), 9999)
