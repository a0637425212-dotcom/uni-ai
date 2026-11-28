"""Discover and validate model IDs on an OpenAI-compatible endpoint (NVIDIA's API catalog by default).

    uv run python -m app.engine.nvidia_models            # chat models + benchmark families
    uv run python -m app.engine.nvidia_models --all      # every model id
    uv run python -m app.engine.nvidia_models --check    # validate UNI_NVIDIA_MODEL; exit 1 if missing

The catalog's /models list includes capability fields on some entries (supports_structured_output,
supports_thinking, supports_tools, context_window). They are reported as the server states them.
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import re
import sys
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import Settings, get_settings

# Models that are not chat/instruct LLMs (embeddings, guards, classifiers, speech, vision-only...).
_NON_CHAT = re.compile(
    r"embed|retriever|rerank|guard|safety|content-safety|clip|riva|translate|detector|pii|gliner|"
    r"calibration|starcoder|cosmos|nvclip|parakeet|canary|topic-control",
    re.I,
)

FAMILIES: dict[str, re.Pattern[str]] = {
    "deepseek": re.compile(r"deepseek", re.I),
    "kimi": re.compile(r"kimi|moonshot", re.I),
    "qwen": re.compile(r"qwen|qwq", re.I),
    "llama": re.compile(r"(^|/)(meta/)?llama", re.I),
    "nemotron": re.compile(r"nemotron", re.I),
}


@dataclass
class ModelInfo:
    id: str
    owned_by: str = ""
    context_window: int | None = None
    supports_structured_output: bool | None = None
    supports_thinking: bool | None = None
    supports_tools: bool | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def is_chat(self) -> bool:
        return not _NON_CHAT.search(self.id)

    @property
    def family(self) -> str | None:
        if not self.is_chat:
            return None
        return next((name for name, pat in FAMILIES.items() if pat.search(self.id)), None)


def _parse(payload: dict[str, Any]) -> list[ModelInfo]:
    out = []
    for raw in payload.get("data", []):
        if not isinstance(raw, dict) or "id" not in raw:
            continue
        out.append(
            ModelInfo(
                id=str(raw["id"]),
                owned_by=str(raw.get("owned_by", "")),
                context_window=raw.get("context_window"),
                supports_structured_output=raw.get("supports_structured_output"),
                supports_thinking=raw.get("supports_thinking"),
                supports_tools=raw.get("supports_tools"),
                extra={k: v for k, v in raw.items() if k not in {"id", "object", "created", "owned_by"}},
            )
        )
    return sorted(out, key=lambda m: m.id)


async def list_models(settings: Settings | None = None, *, http: httpx.AsyncClient | None = None) -> list[ModelInfo]:
    settings = settings or get_settings()
    headers = {"Accept": "application/json"}
    if settings.nvidia_api_key:
        headers["Authorization"] = f"Bearer {settings.nvidia_api_key.get_secret_value()}"
    url = settings.nvidia_base_url.rstrip("/") + "/models"
    owns = http is None
    http = http or httpx.AsyncClient(timeout=20)
    try:
        r = await http.get(url, headers=headers)
        r.raise_for_status()
        return _parse(r.json())
    finally:
        if owns:
            await http.aclose()


def validate_model(model_id: str, models: list[ModelInfo]) -> tuple[bool, list[str]]:
    """(found, close matches). A model that exists but isn't a chat model counts as not found."""
    ids = [m.id for m in models if m.is_chat]
    if model_id in ids:
        return True, []
    return False, difflib.get_close_matches(model_id, ids, n=3, cutoff=0.4)


def benchmark_candidates(models: list[ModelInfo]) -> dict[str, list[ModelInfo]]:
    return {name: [m for m in models if m.family == name] for name in FAMILIES}


def _flag(v: bool | None) -> str:
    return "?" if v is None else ("yes" if v else "no")


async def _main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all", action="store_true", help="list every model id, not only chat models")
    ap.add_argument("--check", action="store_true", help="validate the configured UNI_NVIDIA_MODEL")
    args = ap.parse_args(argv)
    settings = get_settings()
    try:
        models = await list_models(settings)
    except httpx.HTTPError as exc:
        print(f"Couldn't list models at {settings.nvidia_base_url}: {type(exc).__name__}", file=sys.stderr)
        return 2

    shown = models if args.all else [m for m in models if m.is_chat]
    print(f"{len(models)} models at {settings.nvidia_base_url} ({sum(m.is_chat for m in models)} chat)\n")
    print(f"{'model':58} {'family':9} {'json':5} {'think':5} {'tools':5} context")
    for m in shown:
        print(
            f"{m.id:58} {m.family or '-':9} {_flag(m.supports_structured_output):5} "
            f"{_flag(m.supports_thinking):5} {_flag(m.supports_tools):5} {m.context_window or '?'}"
        )
    print("\nBenchmark families:")
    for name, items in benchmark_candidates(models).items():
        print(f"  {name:9} {', '.join(m.id for m in items) or 'not available on this endpoint'}")

    found, close = validate_model(settings.nvidia_model, models)
    print(f"\nConfigured UNI_NVIDIA_MODEL: {settings.nvidia_model} -> {'available' if found else 'NOT FOUND'}")
    if not found and close:
        print(f"  Did you mean: {', '.join(close)}")
    return 0 if (found or not args.check) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main(sys.argv[1:])))
