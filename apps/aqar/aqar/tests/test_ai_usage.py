"""AI cost tracking: prices, usage rows, per-listing totals, the daily alert and the report."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, nowdate

from aqar.ai import claude, openai_embeddings, openai_stt, pricing, usage
from aqar.aqar.report.ai_cost_per_listing import ai_cost_per_listing as report
from aqar.tests.utils import make_app_user, make_listing

PHONE = "+201005550601"


def _settings(**values):
	s = frappe.get_doc("App Settings")
	s.update(values)
	s.save(ignore_permissions=True)
	frappe.clear_document_cache("App Settings", "App Settings")
	return s


class AIUsageTestCase(FrappeTestCase):
	def setUp(self):
		frappe.db.delete("AI Usage Log")
		self._old = frappe.get_doc("App Settings").as_dict()
		_settings(usd_to_egp=50, ai_cost_alert_egp=1, ai_prices=[])

	def tearDown(self):
		frappe.db.rollback()
		frappe.clear_document_cache("App Settings", "App Settings")


class TestPricing(AIUsageTestCase):
	def test_built_in_price(self):
		self.assertEqual(pricing.price_for("claude-opus-5-5").input, 4.0)

	def test_dated_model_id_uses_base_price(self):
		self.assertEqual(pricing.price_for("claude-opus-5-5-20261101"), pricing.BUILT_IN["claude-opus-5-5"])

	def test_settings_row_wins(self):
		_settings(ai_prices=[{"model": "claude-opus-5-5", "input_usd_per_mtok": 1, "output_usd_per_mtok": 2}])
		price = pricing.price_for("claude-opus-5-5")
		self.assertEqual((price.input, price.output), (1, 2))

	def test_settings_row_adds_an_unknown_model(self):
		self.assertIsNone(pricing.price_for("new-model"))
		_settings(ai_prices=[{"model": "new-model", "input_usd_per_mtok": 3}])
		self.assertEqual(pricing.price_for("new-model").input, 3)

	def test_cost_counts_every_token_kind(self):
		price = pricing.Price(input=4, output=20, cache_read=0.2, cache_write=5, audio_input=6)
		cost = pricing.cost_usd(
			price,
			input_tokens=1_000_000,
			output_tokens=100_000,
			cache_read_tokens=1_000_000,
			cache_write_tokens=200_000,
			audio_tokens=500_000,
		)
		self.assertAlmostEqual(cost, 4 + 2 + 0.2 + 1 + 3)


class TestRecord(AIUsageTestCase):
	def setUp(self):
		super().setUp()
		self.user = make_app_user(PHONE, role="owner")
		self.listing = make_listing(self.user.name)

	def test_row_with_context_and_egp_cost(self):
		with usage.context("listing_parse", "Listing", self.listing.name):
			name = usage.record("anthropic", "claude-opus-5-5", input_tokens=2000, output_tokens=500)
		row = frappe.get_doc("AI Usage Log", name)
		self.assertEqual(
			(row.feature, row.reference_doctype, row.reference_name),
			("listing_parse", "Listing", self.listing.name),
		)
		usd = (2000 * 4 + 500 * 20) / 1e6
		self.assertAlmostEqual(row.cost_usd, usd)
		self.assertAlmostEqual(row.cost_egp, usd * 50)
		self.assertFalse(row.price_missing)

	def test_adds_to_the_listing_total(self):
		with usage.context("listing_parse", "Listing", self.listing.name):
			usage.record("anthropic", "claude-opus-5-5", input_tokens=1_000_000)  # $4 = 200 EGP
			usage.record("openai", "text-embedding-3-small", input_tokens=1_000_000)  # $0.02 = 1 EGP
		self.assertAlmostEqual(frappe.db.get_value("Listing", self.listing.name, "ai_cost_egp"), 201)
		self.assertAlmostEqual(usage.listing_cost(self.listing.name), 201)

	def test_listing_save_keeps_the_logged_total(self):
		stale = frappe.get_doc("Listing", self.listing.name)  # loaded before the AI call
		with usage.context("listing_parse", "Listing", self.listing.name):
			usage.record("anthropic", "claude-opus-5-5", input_tokens=1_000_000)
		stale.title = "تعديل"
		stale.save(ignore_permissions=True)
		self.assertAlmostEqual(frappe.db.get_value("Listing", self.listing.name, "ai_cost_egp"), 200)

	def test_unknown_model_is_flagged_not_failed(self):
		name = usage.record("anthropic", "mystery-model", input_tokens=10)
		row = frappe.get_doc("AI Usage Log", name)
		self.assertTrue(row.price_missing)
		self.assertEqual(row.cost_egp, 0)
		self.assertEqual(row.feature, "other")

	def test_context_is_restored_after_the_block(self):
		with usage.context("search_parse"):
			with usage.context("eval"):
				self.assertEqual(usage.current().feature, "eval")
			self.assertEqual(usage.current().feature, "search_parse")
		self.assertEqual(usage.current().feature, "other")

	def test_unknown_feature_becomes_other(self):
		with usage.context("made_up"):
			self.assertEqual(usage.current().feature, "other")

	def test_recording_never_raises(self):
		with patch("aqar.ai.usage.pricing.price_for", side_effect=RuntimeError("db down")):
			self.assertIsNone(usage.record("anthropic", "claude-opus-5-5", input_tokens=1))


class TestProvidersRecordUsage(AIUsageTestCase):
	def test_claude_records_tokens_including_cache(self):
		response = SimpleNamespace(
			stop_reason="end_turn",
			model="claude-opus-5-5",
			content=[SimpleNamespace(type="text", text='{"a": 1}')],
			usage=SimpleNamespace(
				input_tokens=100,
				output_tokens=50,
				cache_read_input_tokens=1000,
				cache_creation_input_tokens=0,
			),
		)
		client = MagicMock()
		client.beta.messages.create.return_value = response
		with patch("aqar.ai.claude._client", return_value=client), usage.context("search_parse"):
			claude.structured("sys", "user", {"type": "object"})
		row = frappe.get_last_doc("AI Usage Log")
		self.assertEqual((row.provider, row.feature), ("anthropic", "search_parse"))
		self.assertEqual((row.input_tokens, row.output_tokens, row.cache_read_tokens), (100, 50, 1000))

	def test_claude_records_even_a_refusal(self):
		response = SimpleNamespace(
			stop_reason="refusal",
			model="claude-opus-5-5",
			content=[],
			usage=SimpleNamespace(input_tokens=7, output_tokens=0),
		)
		client = MagicMock()
		client.beta.messages.create.return_value = response
		with patch("aqar.ai.claude._client", return_value=client), self.assertRaises(claude.ClaudeError):
			claude.structured("sys", "user", {"type": "object"})
		self.assertEqual(frappe.get_last_doc("AI Usage Log").input_tokens, 7)

	def test_transcription_tokens_split_audio_and_text(self):
		openai_stt.record_usage(
			"gpt-4o-transcribe",
			{
				"type": "tokens",
				"input_tokens": 1100,
				"input_token_details": {"audio_tokens": 1000, "text_tokens": 100},
				"output_tokens": 80,
			},
		)
		row = frappe.get_last_doc("AI Usage Log")
		self.assertEqual((row.audio_tokens, row.input_tokens, row.output_tokens), (1000, 100, 80))
		self.assertAlmostEqual(row.cost_usd, (1000 * 6 + 100 * 2.5 + 80 * 10) / 1e6)

	def test_transcription_by_duration(self):
		openai_stt.record_usage("whisper-1", {"type": "duration", "seconds": 42})
		row = frappe.get_last_doc("AI Usage Log")
		self.assertEqual(row.audio_seconds, 42)
		self.assertTrue(row.price_missing)

	def test_embeddings_record_prompt_tokens(self):
		resp = MagicMock()
		resp.json.return_value = {
			"model": "text-embedding-3-small",
			"data": [{"embedding": [0.1, 0.2]}],
			"usage": {"prompt_tokens": 321, "total_tokens": 321},
		}
		with (
			patch("aqar.ai.openai_embeddings.api_key", return_value="k"),
			patch("aqar.ai.openai_embeddings.requests.post", return_value=resp),
		):
			self.assertEqual(openai_embeddings.embed("نص"), [0.1, 0.2])
		self.assertEqual(frappe.get_last_doc("AI Usage Log").input_tokens, 321)


class TestDailyCheckAndReport(AIUsageTestCase):
	def setUp(self):
		super().setUp()
		self.user = make_app_user(PHONE, role="owner")
		self.cheap = make_listing(self.user.name)
		self.pricey = make_listing(self.user.name)
		self.yesterday = add_days(nowdate(), -1)

	def _log(self, listing, egp, day):
		name = usage.record("anthropic", "claude-opus-5-5", input_tokens=0)
		frappe.db.set_value(
			"AI Usage Log",
			name,
			{
				"reference_doctype": "Listing",
				"reference_name": listing,
				"feature": "listing_parse",
				"cost_egp": egp,
				"creation": f"{day} 12:00:00",
			},
			update_modified=False,
		)

	def test_stats_average_per_listing(self):
		self._log(self.cheap.name, 0.4, self.yesterday)
		self._log(self.pricey.name, 1.0, self.yesterday)
		self._log(self.pricey.name, 1.6, self.yesterday)
		self._log(self.pricey.name, 99, nowdate())  # today: not counted
		stats = usage.listing_cost_stats(self.yesterday)
		self.assertEqual(stats["listings"], 2)
		self.assertAlmostEqual(stats["avg_egp"], 1.5)
		self.assertEqual(stats["max_listing"], self.pricey.name)

	def test_alert_when_over_limit(self):
		frappe.db.delete("Notification Log", {"subject": ["like", "AI cost per listing%"]})
		self._log(self.pricey.name, 3, self.yesterday)
		stats = usage.daily_cost_check()
		self.assertAlmostEqual(stats["avg_egp"], 3)
		self.assertTrue(frappe.db.exists("Notification Log", {"subject": ["like", "AI cost per listing%"]}))
		self.assertTrue(frappe.db.exists("Error Log", {"method": "AI cost over limit"}))

	def test_no_alert_under_limit(self):
		self._log(self.cheap.name, 0.5, self.yesterday)
		self.assertIsNone(usage.daily_cost_check())

	def test_report_by_day_and_by_listing(self):
		self._log(self.cheap.name, 0.5, self.yesterday)
		self._log(self.pricey.name, 2.5, self.yesterday)
		filters = {"from_date": add_days(nowdate(), -7), "to_date": nowdate()}
		_columns, rows, _msg, chart = report.execute({**filters, "group_by": "Day"})
		day = next(r for r in rows if getdate(r.day) == getdate(self.yesterday))
		self.assertEqual(day.listings, 2)
		self.assertAlmostEqual(day.avg_per_listing, 1.5)
		self.assertEqual(day.over_limit, 1)
		self.assertTrue(chart)
		_columns, rows = report.execute({**filters, "group_by": "Listing"})
		self.assertEqual(rows[0].listing, self.pricey.name)
		_columns, rows = report.execute({**filters, "group_by": "Feature"})
		self.assertEqual(rows[0].feature, "listing_parse")
