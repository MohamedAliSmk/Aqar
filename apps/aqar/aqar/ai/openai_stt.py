"""OpenAI speech-to-text provider. Call only from background jobs, never in a request.

PRD names Gemini or OpenAI transcribe for Egyptian Arabic; OpenAI is wired first
(guess: either works, this one is a single REST call). Add Gemini as its own
module and a new option in App Settings > stt_provider.
"""

import requests
from frappe.utils.password import get_decrypted_password

from aqar import settings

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
	return (resp.json().get("text") or "").strip()
