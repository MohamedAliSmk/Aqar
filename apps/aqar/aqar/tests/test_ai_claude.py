from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from frappe.tests.utils import FrappeTestCase

from aqar.ai import claude


def _response(text='{"a": 1}', stop_reason="end_turn"):
	return SimpleNamespace(
		stop_reason=stop_reason,
		model="claude-opus-5-5",
		content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
		usage=SimpleNamespace(input_tokens=10, output_tokens=5),
	)


class TestClaudeStructured(FrappeTestCase):
	def call(self, response):
		client = MagicMock()
		client.beta.messages.create.return_value = response
		with patch("aqar.ai.claude._client", return_value=client):
			return claude.structured("sys", "user", {"type": "object"}), client.beta.messages.create

	def test_returns_parsed_json_and_usage(self):
		result, create = self.call(_response())
		self.assertEqual(result.data, {"a": 1})
		self.assertEqual(result.input_tokens, 10)
		kwargs = create.call_args.kwargs
		self.assertEqual(kwargs["output_config"]["format"]["type"], "json_schema")
		self.assertEqual(kwargs["fallbacks"], "default")
		self.assertIn(claude.FALLBACK_BETA, kwargs["betas"])
		self.assertEqual(kwargs["model"], "claude-opus-5-5")
		self.assertNotIn("thinking", kwargs)

	def test_refusal_raises(self):
		with self.assertRaises(claude.ClaudeError):
			self.call(_response(stop_reason="refusal"))

	def test_truncation_raises(self):
		with self.assertRaises(claude.ClaudeError):
			self.call(_response(stop_reason="max_tokens"))

	def test_bad_json_raises(self):
		with self.assertRaises(claude.ClaudeError):
			self.call(_response(text="{nope"))

	def test_missing_key_raises(self):
		with (
			patch("aqar.ai.claude.get_decrypted_password", return_value=None),
			self.assertRaises(claude.ClaudeNotConfigured),
		):
			claude._client()
