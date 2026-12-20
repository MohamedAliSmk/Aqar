"""AI prices in USD per 1M tokens, and the cost of one call.

App Settings > AI Prices wins over the built-in table below, so a price change
is a settings edit, not a deploy. Built-in prices were read on 2026-12-20 from
the Anthropic model table and https://developers.openai.com/api/docs/pricing.

Guess: Anthropic cache writes cost 1.25x the input price (5-minute cache);
the price page we read lists cache reads only.
"""

from dataclasses import dataclass

import frappe

from aqar import settings


@dataclass(frozen=True)
class Price:
	input: float = 0.0
	output: float = 0.0
	cache_read: float = 0.0
	cache_write: float = 0.0
	audio_input: float = 0.0


BUILT_IN = {
	# Anthropic
	"claude-opus-5-5": Price(input=4.0, output=20.0, cache_read=0.20, cache_write=5.0),
	"claude-opus-5": Price(input=5.0, output=25.0, cache_read=0.50, cache_write=6.25),
	"claude-opus-4-8": Price(input=5.0, output=25.0, cache_read=0.50, cache_write=6.25),
	"claude-sonnet-5-5": Price(input=2.0, output=10.0, cache_read=0.10, cache_write=2.5),
	"claude-sonnet-5": Price(input=2.0, output=10.0, cache_read=0.20, cache_write=2.5),
	"claude-haiku-5-5": Price(input=0.10, output=0.50, cache_read=0.01, cache_write=0.125),
	# OpenAI
	"gpt-4o-transcribe": Price(input=2.5, output=10.0, audio_input=6.0),
	"gpt-4o-mini-transcribe": Price(input=1.25, output=5.0, audio_input=3.0),
	"text-embedding-3-small": Price(input=0.02),
}

# Used when a model has no price at all; the log row is flagged price_missing.
DEFAULT_USD_TO_EGP = 50.0  # Guess for 2026-12; set the real rate in App Settings.


def _from_settings(model: str) -> Price | None:
	for row in frappe.get_cached_doc("App Settings").get("ai_prices") or []:
		if (row.model or "").strip() == model:
			return Price(
				input=row.input_usd_per_mtok or 0.0,
				output=row.output_usd_per_mtok or 0.0,
				cache_read=row.cache_read_usd_per_mtok or 0.0,
				cache_write=row.cache_write_usd_per_mtok or 0.0,
				audio_input=row.audio_input_usd_per_mtok or 0.0,
			)
	return None


def price_for(model: str | None) -> Price | None:
	"""Settings row first, then the built-in table. Dated model ids fall back to their base id."""
	if not model:
		return None
	if found := _from_settings(model):
		return found
	if model in BUILT_IN:
		return BUILT_IN[model]
	# e.g. "claude-opus-5-5-20261101" -> "claude-opus-5-5"
	for known in sorted(BUILT_IN, key=len, reverse=True):
		if model.startswith(known + "-"):
			return BUILT_IN[known]
	return None


def cost_usd(
	price: Price,
	*,
	input_tokens: int = 0,
	output_tokens: int = 0,
	cache_read_tokens: int = 0,
	cache_write_tokens: int = 0,
	audio_tokens: int = 0,
) -> float:
	"""Cost of one call. `input_tokens` excludes cache and audio tokens (Anthropic and
	OpenAI both report those separately)."""
	total = (
		input_tokens * price.input
		+ output_tokens * price.output
		+ cache_read_tokens * price.cache_read
		+ cache_write_tokens * price.cache_write
		+ audio_tokens * price.audio_input
	)
	return total / 1_000_000


def usd_to_egp() -> float:
	return float(settings.get("usd_to_egp") or DEFAULT_USD_TO_EGP)
