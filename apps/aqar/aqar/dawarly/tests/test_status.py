"""Status machine and commission maths. Plain unittest (no database)."""

import unittest
from itertools import pairwise

from .. import money
from .. import status as S


class TestStatusMachine(unittest.TestCase):
	def test_happy_path(self):
		path = ["new", "paid", "searching", "shortlisted", "viewing", "closed_won"]
		for old, new in pairwise(path):
			with self.subTest(old=old, new=new):
				self.assertTrue(S.can_move(old, new))

	def test_closed_states_are_final(self):
		for closed in S.CLOSED:
			for new in S.STATUSES:
				if new != closed:
					self.assertFalse(S.can_move(closed, new), (closed, new))

	def test_unpaid_request_cant_skip_payment(self):
		for new in ("searching", "shortlisted", "viewing", "closed_won", "refunded"):
			self.assertFalse(S.can_move("new", new), new)
		self.assertTrue(S.can_move("new", "closed_lost"))

	def test_refund_and_loss_from_every_open_state(self):
		for old in S.OPEN:
			self.assertTrue(S.can_move(old, "refunded"), old)
			self.assertTrue(S.can_move(old, "closed_lost"), old)
			self.assertTrue(S.can_move(old, "closed_won"), old)

	def test_viewing_can_go_back(self):
		self.assertTrue(S.can_move("viewing", "shortlisted"))
		self.assertTrue(S.can_move("viewing", "searching"))
		self.assertFalse(S.can_move("shortlisted", "paid"))

	def test_same_and_unknown(self):
		self.assertTrue(S.can_move("viewing", "viewing"))
		self.assertTrue(S.can_move(None, "new"))
		self.assertFalse(S.can_move("paid", "nope"))
		with self.assertRaises(S.InvalidTransition):
			S.check("refunded", "paid")

	def test_every_status_has_label_and_transitions(self):
		self.assertEqual(set(S.TRANSITIONS), set(S.STATUSES))
		self.assertEqual(set(S.LABELS_AR), set(S.STATUSES))
		for targets in S.TRANSITIONS.values():
			self.assertTrue(set(targets) <= set(S.STATUSES))


class TestCommission(unittest.TestCase):
	def test_rent_half_month_minus_fee(self):
		self.assertEqual(money.commission("rent", 15000, 50, None, 150), (7350, 150))

	def test_sale_rate_unset_leaves_it_to_ops(self):
		self.assertEqual(money.commission("sale", 3_000_000, 50, None, 150), (None, 0.0))
		self.assertEqual(money.commission("sale", 3_000_000, 50, 1.5, 150), (44850, 150))

	def test_fee_never_makes_it_negative(self):
		self.assertEqual(money.commission("rent", 200, 50, None, 150), (0, 100))

	def test_no_price_or_purpose(self):
		self.assertEqual(money.commission("rent", 0, 50, None, 150), (None, 0.0))
		self.assertEqual(money.commission(None, 1000, 50, 2, 150), (None, 0.0))
		self.assertEqual(money.commission("rent", 1000, 50, None), (500, 0))
