"""Server-side list of the providers in packages/integrations (the TypeScript registry is the source of truth
for names, links and capabilities; `tests/test_subscriptions.py` checks the two lists match).

`observable` = UNI.AI can see activity there at all (the extension optimizes prompts in the page). Only for
those can "no activity seen" mean anything, and even then it only counts prompts optimized with UNI.AI.
"""

PROVIDERS: dict[str, dict[str, object]] = {
    "chatgpt": {"name": "ChatGPT", "observable": True},
    "claude": {"name": "Claude", "observable": True},
    "gemini": {"name": "Gemini", "observable": False},
    "grok": {"name": "Grok", "observable": False},
    "perplexity": {"name": "Perplexity", "observable": False},
    "deepseek": {"name": "DeepSeek", "observable": False},
    "mistral": {"name": "Le Chat (Mistral)", "observable": False},
    "midjourney": {"name": "Midjourney", "observable": False},
    "runway": {"name": "Runway", "observable": False},
    "elevenlabs": {"name": "ElevenLabs", "observable": False},
    "huggingface": {"name": "Hugging Face", "observable": False},
    "anthropic-api": {"name": "Anthropic API", "observable": False},
    "openrouter": {"name": "OpenRouter", "observable": False},
}

OTHER = "other"  # a provider not in the list; the user names it


def provider_name(provider_id: str, custom: str | None = None) -> str:
    if provider_id == OTHER:
        return custom or "Other"
    return str(PROVIDERS.get(provider_id, {}).get("name", provider_id))
