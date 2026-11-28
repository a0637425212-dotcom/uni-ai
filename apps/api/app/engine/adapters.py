"""Target adapters (spec §30): what each target can hand back and how it reads a prompt.

Capabilities come from targets.json (phase 0): every field there cites the vendor's own page and a date. A
field becomes a claim only when its basis is "page" (stated on the cited page). A summary of an unread part,
an inference from examples, "not found" and "blocked" all count as unknown, and UNI then claims nothing either
way. Targets that aren't in targets.json (DeepSeek, Le Chat, the generic target) have no capability claims.

What is hand-written here is presentation only: the display name of the code workspace and short notes about
section style for structured prompts.
"""

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

TARGETS_FILE = Path(__file__).with_name("targets.json")
CLAIM_BASIS = frozenset({"page"})
# Kinds in targets.json. Assistants answer in text; the others are tools that make one kind of media.
ASSISTANT_KINDS = frozenset({"chat", "search"})
# targets.json outputs key → engine modality
_OUTPUT_MODALITY = {"text": "text", "image": "image", "video": "video", "audio_file": "audio"}
# How the code workspace is named inside a sentence ("Put the complete code in an artifact.").
_WORKSPACE_PHRASE = {"artifacts": "an artifact", "inline code blocks": "a code block", "canvas": "Canvas"}
# Hand-written structured-prompt notes (presentation, not capability).
_STYLE_NOTES = {
    "claude": "Claude follows clearly delimited sections well; XML-style tags such as <context> are idiomatic.",
    "chatgpt": "Markdown headings and bullet lists render well in ChatGPT.",
    "gemini": "Markdown headings render well in Gemini.",
}
_UNDOCUMENTED = {"deepseek": "DeepSeek", "mistral": "Le Chat", "generic": "AI assistant"}


@dataclass(frozen=True)
class Fact:
    """One field of targets.json, with where it came from."""

    value: Any
    basis: str
    source: tuple[str, ...] = ()
    verified_on: str | None = None
    note: str | None = None

    @property
    def claim(self) -> Any:
        """The value when the vendor's page states it, else None (no claim)."""
        return self.value if self.basis in CLAIM_BASIS else None


@dataclass(frozen=True)
class TargetProfile:
    id: str
    name: str
    section_style: str  # "xml" | "markdown"
    has_web_access: bool  # a search product: every answer comes from the web
    notes: tuple[str, ...]
    # What the target can hand back. None: not documented, so the compiler makes no claim either way.
    creates_images: bool | None = None
    code_canvas: str = ""  # where code and pages show up, as a phrase ("an artifact", "a code block")
    creates_video: bool | None = None
    creates_audio: bool | None = None
    creates_text: bool | None = None
    kind: str = "chat"  # chat | search | image | video | audio | platform
    vendor: str = ""
    prompt_format: str | None = None  # natural_language | xml_tags | text_with_audio_tags
    durations_s: tuple[float | None, float | None, str] | None = None  # (min, max, note) for clips
    prompting_notes: tuple[str, ...] = ()  # the vendor's own prompting guidance (page basis only)
    documented: bool = False  # loaded from targets.json
    facts: dict[str, Fact] = field(default_factory=dict, compare=False, hash=False, repr=False)

    @property
    def dedicated(self) -> bool:
        """A media tool (Nano Banana, Kling, ElevenLabs…), not an assistant: the prompt is the description itself."""
        return self.kind not in ASSISTANT_KINDS

    def makes(self, modality: str) -> bool | None:
        """Whether the target hands back this modality (motion counts as video). None: not documented."""
        m = "video" if modality == "motion" else modality
        if m == "code":
            m = "text"
        return {
            "text": self.creates_text,
            "image": self.creates_images,
            "video": self.creates_video,
            "audio": self.creates_audio,
        }.get(m)


# Kept for older imports.
PlatformProfile = TargetProfile


def _fact(raw: Any) -> Fact | None:
    if not isinstance(raw, dict) or "basis" not in raw:
        return None
    return Fact(
        value=raw.get("value"),
        basis=str(raw["basis"]),
        source=tuple(raw.get("source") or ()),
        verified_on=raw.get("verified_on"),
        note=raw.get("note"),
    )


def _durations(f: Fact | None) -> tuple[float | None, float | None, str] | None:
    """A single documented clip range, e.g. {"min": 3, "max": 15}. Per-model tables (Higgsfield) stay out."""
    v = f.claim if f else None
    if not isinstance(v, dict) or not ({"min", "max"} & v.keys()):
        return None
    lo, hi = v.get("min"), v.get("max")
    if not all(x is None or isinstance(x, int | float) for x in (lo, hi)):
        return None
    note = ""
    if isinstance(v.get("max_ultra_plan"), int | float):
        note = f"{v['max_ultra_plan']:g} on the Ultra plan"
    return (lo, hi, note)


def _profile(tid: str, raw: dict[str, Any]) -> TargetProfile:
    facts = {k: f for k, v in raw.items() if (f := _fact(v))}
    outputs = {k: _fact(v) for k, v in (raw.get("outputs") or {}).items()}
    for k, f in outputs.items():
        if f:
            facts[f"outputs.{k}"] = f
    makes = {_OUTPUT_MODALITY[k]: f.claim for k, f in outputs.items() if f and k in _OUTPUT_MODALITY}
    kind = str(raw.get("kind") or "chat")
    if kind not in ASSISTANT_KINDS:
        # A dedicated tool lists what it makes; what it doesn't list it doesn't make (Nano Banana: images only).
        # A listed output with no page claim (Midjourney, blocked) stays unknown.
        makes = {m: makes[m] if m in makes else False for m in ("text", "image", "video", "audio")}
    fmt = facts.get("prompt_format")
    workspace = facts.get("code_workspace")
    ws = str(workspace.claim) if workspace and workspace.claim else ""
    notes_f = facts.get("prompting_notes")
    notes = tuple(notes_f.claim) if notes_f and isinstance(notes_f.claim, list) else ()
    style = "xml" if fmt and fmt.claim == "xml_tags" else "markdown"
    return TargetProfile(
        id=tid,
        name=str(raw.get("name") or tid),
        section_style=style,
        has_web_access=kind == "search",
        notes=(_STYLE_NOTES[tid],) if tid in _STYLE_NOTES else (),
        creates_images=makes.get("image"),
        code_canvas=_WORKSPACE_PHRASE.get(ws.lower(), ws),
        creates_video=makes.get("video"),
        creates_audio=makes.get("audio"),
        creates_text=makes.get("text"),
        kind=kind,
        vendor=str(raw.get("vendor") or ""),
        prompt_format=fmt.claim if fmt else None,
        durations_s=_durations(facts.get("durations_s")),
        prompting_notes=notes,
        documented=True,
        facts=facts,
    )


@lru_cache
def load_targets(path: str = str(TARGETS_FILE)) -> dict[str, TargetProfile]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    profiles = {tid: _profile(tid, raw) for tid, raw in data["targets"].items()}
    for tid, name in _UNDOCUMENTED.items():
        profiles.setdefault(tid, TargetProfile(tid, name, "markdown", False, ()))
    return profiles


def profile_for(platform: str) -> TargetProfile:
    targets = load_targets()
    return targets.get(platform, targets["generic"])


HEADERS: dict[str, dict[str, str]] = {
    "en": {
        "objective": "Objective",
        "context": "Context",
        "approach": "Approach",
        "instructions": "Instructions",
        "constraints": "Constraints",
        "output": "Output",
        "unknowns": "If information is missing",
    },
    "fr": {
        "objective": "Objectif",
        "context": "Contexte",
        "approach": "Démarche",
        "instructions": "Consignes",
        "constraints": "Contraintes",
        "output": "Livrable",
        "unknowns": "Si des informations manquent",
    },
    "ar": {
        "objective": "الهدف",
        "context": "السياق",
        "approach": "المنهجية",
        "instructions": "التعليمات",
        "constraints": "القيود",
        "output": "المخرجات",
        "unknowns": "إذا كانت هناك معلومات ناقصة",
    },
}


def headers_for(language: str) -> dict[str, str]:
    if language in HEADERS:
        return HEADERS[language]
    if language == "ary":  # Darija: Arabic-script users get Arabic headers; Latin-script users get English.
        return HEADERS["en"]
    return HEADERS["en"]


def section(style: str, key: str, title: str, body: str) -> str:
    if style == "xml":
        return f"<{key}>\n{body}\n</{key}>"
    return f"## {title}\n{body}"
