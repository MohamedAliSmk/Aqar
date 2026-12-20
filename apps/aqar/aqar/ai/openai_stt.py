"""OpenAI speech-to-text provider. Call only from background jobs, never in a request.

PRD names Gemini or OpenAI transcribe for Egyptian Arabic; OpenAI is wired first
(guess: either works, this one is a single REST call). Add Gemini as its own
module and a new option in App Settings > stt_provider.
"""

import requests
from frappe.utils.password import get_decrypted_password

from aqar import settings
from aqar.ai import usage

URL = "https://api.openai.com/v1/audio/transcriptions"
TIMEOUT = 120
# Nudges the model toward Egyptian dialect and real-estate words.
PROMPT = "إعلان شقة بالعامية المصرية: إيجار، بيع، أوض، حمامات، متر، دور، تشطيب، مفروش، جنيه، مقدم، تأمين."


class STTNotConfigured(Exception):
	pass


def transcribe(audio: bytes, filename: str, content_type: str) -> str:
	key = get_decrypted_password("App Settings", "App Settings", "openai_api_key", raise_exception=False)
	if not key:
		raise STTNotConfigured("Set the OpenAI API key in App Settings")
	resp = requests.post(
		URL,
		headers={"Authorization": f"Bearer {key}"},
		files={"file": (filename, audio, content_type)},
		data={
			"model": settings.get("stt_model"),
			"language": "ar",
			"response_format": "json",
			"prompt": PROMPT,
		},
		timeout=TIMEOUT,
	)
	resp.raise_for_status()
	body = resp.json()
	record_usage(settings.get("stt_model"), body.get("usage") or {})
	return (body.get("text") or "").strip()


def record_usage(model: str, u: dict):
	"""gpt-4o-transcribe reports tokens; whisper-1 reports seconds (no token price)."""
	if u.get("type") == "duration":
		usage.record("openai", model, audio_seconds=u.get("seconds") or 0)
		return
	details = u.get("input_token_details") or {}
	audio = details.get("audio_tokens")
	text = details.get("text_tokens")
	if audio is None:  # no breakdown: count all input as audio
		audio, text = u.get("input_tokens") or 0, 0
	usage.record(
		"openai",
		model,
		input_tokens=text or 0,
		audio_tokens=audio or 0,
		output_tokens=u.get("output_tokens") or 0,
	)
