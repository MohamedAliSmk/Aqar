"""Text embeddings dispatcher: picks the provider set in App Settings.

Used by dedup for the description-similarity signal. When no provider is set
up, ``embed`` returns None and that signal scores 0.
"""

from aqar import settings
from aqar.ai import openai_embeddings

PROVIDERS = {
	"openai": (openai_embeddings.embed, openai_embeddings.api_key),
}
MAX_CHARS = 2000


def configured() -> bool:
	provider = PROVIDERS.get(settings.get("embedding_provider"))
	return bool(provider and provider[1]())


def embed(text: str) -> list[float] | None:
	text = " ".join((text or "").split())[:MAX_CHARS]
	if not text or not configured():
		return None
	return PROVIDERS[settings.get("embedding_provider")][0](text)
