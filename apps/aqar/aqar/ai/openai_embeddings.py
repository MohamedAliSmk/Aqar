"""OpenAI embeddings provider. Call only from background jobs, never in a request.

Guess: the PRD asks for "a multilingual embeddings model" without naming one.
text-embedding-3-small handles Arabic, reuses the OpenAI key we already keep
for speech-to-text, and is cheap. We ask for 256 dimensions: plenty for
"is this the same apartment description" and small enough to store as JSON
on the Listing.
"""

import requests
from frappe.utils.password import get_decrypted_password

from aqar import settings
from aqar.ai import usage

URL = "https://api.openai.com/v1/embeddings"
TIMEOUT = 30
DIMENSIONS = 256


class EmbeddingsNotConfigured(Exception):
	pass


def api_key() -> str | None:
	return get_decrypted_password("App Settings", "App Settings", "openai_api_key", raise_exception=False)


def embed(text: str) -> list[float]:
	key = api_key()
	if not key:
		raise EmbeddingsNotConfigured("Set the OpenAI API key in App Settings")
	resp = requests.post(
		URL,
		headers={"Authorization": f"Bearer {key}"},
		json={"model": settings.get("embedding_model"), "input": text, "dimensions": DIMENSIONS},
		timeout=TIMEOUT,
	)
	resp.raise_for_status()
	body = resp.json()
	usage.record(
		"openai",
		body.get("model") or settings.get("embedding_model"),
		input_tokens=(body.get("usage") or {}).get("prompt_tokens") or 0,
	)
	return [float(x) for x in body["data"][0]["embedding"]]
