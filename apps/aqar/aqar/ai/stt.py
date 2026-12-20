"""Speech-to-text dispatcher: picks the provider set in App Settings."""

import frappe

from aqar.ai import openai_stt

PROVIDERS = {
	"openai": openai_stt.transcribe,
}


class STTNotConfigured(Exception):
	pass


def transcribe(audio: bytes, filename: str, content_type: str) -> str:
	provider = frappe.get_cached_doc("App Settings").stt_provider or "openai"
	if provider not in PROVIDERS:
		raise STTNotConfigured(f"Unknown speech-to-text provider: {provider}")
	return PROVIDERS[provider](audio, filename, content_type)
