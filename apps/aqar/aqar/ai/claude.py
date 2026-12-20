"""Claude (Anthropic) provider. Call only from background jobs, never in a request.

One entry point, `structured()`, that returns JSON matching a schema via
structured outputs. The API key and model come from App Settings.
"""

import json
from dataclasses import dataclass

import anthropic
from frappe.utils.password import get_decrypted_password

from aqar import settings
from aqar.ai import usage

# Opt in to server-side refusal fallbacks: if the main model declines, the API
# re-runs the request on a fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
TIMEOUT_SECONDS = 60


class ClaudeNotConfigured(Exception):
	pass


class ClaudeError(Exception):
	"""The call finished but gave no usable answer (refusal, truncation, bad JSON)."""


@dataclass
class StructuredResult:
	data: dict
	model: str
	input_tokens: int
	output_tokens: int


def _client() -> anthropic.Anthropic:
	key = get_decrypted_password("App Settings", "App Settings", "anthropic_api_key", raise_exception=False)
	if not key:
		raise ClaudeNotConfigured("Set the Anthropic API key in App Settings")
	return anthropic.Anthropic(api_key=key, timeout=TIMEOUT_SECONDS, max_retries=2)


def structured(
	system: str, user: str, schema: dict, *, max_tokens: int = 4000, effort: str = "low"
) -> StructuredResult:
	"""Ask Claude for one JSON object that matches `schema`."""
	response = _client().beta.messages.create(
		model=settings.get("extraction_model"),
		max_tokens=max_tokens,
		betas=[FALLBACK_BETA],
		fallbacks="default",
		# The system prompt is identical on every call, so it can be cached.
		system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
		messages=[{"role": "user", "content": user}],
		output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
	)
	u = response.usage
	usage.record(
		"anthropic",
		response.model,
		input_tokens=u.input_tokens,
		output_tokens=u.output_tokens,
		cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
		cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
	)
	if response.stop_reason == "refusal":
		raise ClaudeError("Claude declined the request")
	if response.stop_reason == "max_tokens":
		raise ClaudeError("Claude's answer was cut off (max_tokens)")
	text = next((b.text for b in response.content if b.type == "text"), None)
	if not text:
		raise ClaudeError("Claude returned no text")
	try:
		data = json.loads(text)
	except json.JSONDecodeError as e:
		raise ClaudeError(f"Claude returned invalid JSON: {e}") from e
	return StructuredResult(
		data=data,
		model=response.model,
		input_tokens=response.usage.input_tokens,
		output_tokens=response.usage.output_tokens,
	)
