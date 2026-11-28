"""Format policy and target limits: how the upgraded prompt should read, decided before any model call.

The format follows the request and the target, not the mode:
  * prose: image, video, motion, audio, explanation, rewriting, a fix, a short piece of code (a DAX measure, a SQL
    query, one function). One direct instruction in plain
    sentences, no headings.
  * prose+deliverable: copy and content. A short paragraph, then one line naming exactly what to hand back.
  * structured: multi-part software builds, plans, research briefs, or a request the user wrote in sections.
    Headings only for the parts that change the output.
  * target_syntax: a target whose documented input is not a plain instruction. Today only ElevenLabs text to
    speech (the words to be spoken, with [audio tags]). Midjourney and Seedance parameters stay off until their
    syntax is verified (phase 0 report).

A limitation is a message for the user in UNI, never text inside the prompt. Every claim in a warning comes from
a documented field of targets.json (see adapters.py).
"""

import re

from app.engine.adapters import TargetProfile, profile_for
from app.engine.intent import Analysis

PROSE, PROSE_DELIVERABLE, STRUCTURED, TARGET_SYNTAX = "prose", "prose+deliverable", "structured", "target_syntax"
MEDIA = ("image", "video", "motion", "audio")
AUDIO_TAGS = "text_with_audio_tags"


def format_policy(analysis: Analysis, platform: str) -> str:
    if analysis.modality == "audio" and profile_for(platform).prompt_format == AUDIO_TAGS and not analysis.wants_prompt:
        return TARGET_SYNTAX
    if analysis.modality in MEDIA:
        return PROSE
    if analysis.action in ("explanation", "transformation", "debugging"):
        return PROSE
    if analysis.user_structure or analysis.word_count > 80:
        return STRUCTURED
    if analysis.action == "planning" or (analysis.action == "analysis" and "research" in analysis.domains):
        return STRUCTURED
    if analysis.action == "execution" and analysis.complexity != "low":
        return STRUCTURED
    if analysis.modality == "code":  # a DAX measure, a SQL query, a function: one direct instruction, not copy
        return PROSE
    return PROSE_DELIVERABLE


def is_prose(policy: str) -> bool:
    return policy in (PROSE, PROSE_DELIVERABLE)


_VECTOR = ("logo", "icon", "icons", "app icon", "favicon", "emblem", "pictogram", "svg", "شعار")


def is_vector(analysis: Analysis) -> bool:
    """Marks and icons are vector work: a text assistant can hand them back as SVG."""
    return analysis.deliverable == "logo" or any(w in analysis.action_object for w in _VECTOR)


_KIND_NAME = {
    "image": "an image tool",
    "video": "a video tool",
    "audio": "a voice and audio tool",
    "platform": "a media platform",
}
_WANTS = {"text": "text", "code": "code", "image": "an image", "video": "a video", "motion": "an animation", "audio": "audio"}


def limitation_warning(analysis: Analysis, platform: str) -> str:
    """What the target can't hand back for this request, for the user. Empty when it can, or when the target's
    capability isn't documented (no claim either way)."""
    if analysis.wants_prompt:
        return ""
    prof = profile_for(platform)
    m = analysis.modality
    if prof.dedicated:
        if prof.makes(m) is False:
            return (
                f"{prof.name} is {_KIND_NAME.get(prof.kind, 'a media tool')}, and this request asks for "
                f"{_WANTS.get(m, 'something else')}. Pick an assistant such as ChatGPT or Claude as the target."
            )
        return ""
    if m == "image" and prof.creates_images is False and not is_vector(analysis):
        return (
            f"{prof.name} can't generate images. This prompt describes the image directly, so it also works in an "
            "image tool such as ChatGPT or Gemini."
        )
    if m == "video" and prof.creates_video is False:
        return (
            f"{prof.name} can't generate video. This prompt describes the video directly, so it is ready for a "
            "video tool such as Gemini."
        )
    if m == "motion" and prof.creates_video is False:
        return (
            f"{prof.name} can't render an animation as video. The prompt asks for timings, easing and code you can "
            "build in a motion tool."
        )
    if m == "audio" and prof.creates_audio is False:
        return f"{prof.name} can't generate audio. This prompt is ready for a voice or audio tool."
    return ""


_SECONDS = re.compile(
    r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*-?\s*(s|sec|secs|seconds?|second|secondes?|ثوان[يٍ]?|ثانية|minutes?|min|mn|دقيقة|دقائق)(?![a-zà-ÿ])",
    re.I,
)


def requested_seconds(prompt: str) -> float | None:
    """The first clip length the user wrote ("10 secondes", "a 5-second intro", "1 minute"), in seconds."""
    m = _SECONDS.search(prompt)
    if not m:
        return None
    n = float(m.group(1).replace(",", "."))
    return n * 60 if m.group(2).lower().startswith(("min", "mn", "دق")) else n


def _range_text(prof: TargetProfile) -> str:
    lo, hi, note = prof.durations_s or (None, None, "")
    if lo is not None and hi is not None:
        text = f"{lo:g} to {hi:g} seconds"
    elif hi is not None:
        text = f"up to {hi:g} seconds"
    else:
        text = f"at least {lo:g} seconds"
    return f"{text} ({note})" if note else text


def duration_warning(analysis: Analysis, prompt: str, platform: str) -> str:
    """The user's clip length is outside what the target documents. The prompt keeps the user's value."""
    if analysis.modality not in ("video", "motion") or analysis.wants_prompt:
        return ""
    prof = profile_for(platform)
    if not prof.durations_s or prof.makes("video") is not True:
        return ""
    secs = requested_seconds(prompt)
    if secs is None:
        return ""
    lo, hi, note = prof.durations_s
    ultra = float(note.split()[0]) if note and note[0].isdigit() else None
    too_long = hi is not None and secs > (ultra or hi)
    too_short = lo is not None and secs < lo
    if not (too_long or too_short):
        return ""
    return (
        f"{prof.name} documents clips of {_range_text(prof)}. The prompt keeps your {secs:g} seconds; "
        f"you may need to {'split it into several clips' if too_long else 'lengthen it'}."
    )


def target_note(analysis: Analysis, prompt: str, platform: str) -> str:
    """A usage note for a target whose input isn't a plain instruction (ElevenLabs text to speech)."""
    if format_policy(analysis, platform) == TARGET_SYNTAX and spoken_words(prompt):
        return (
            f"Paste this into {profile_for(platform).name} text to speech and choose the voice and model there. "
            "Every plain word is read aloud; delivery is in [audio tags], which work on Eleven v3 and v4."
        )
    return ""


def target_warnings(analysis: Analysis, prompt: str, platform: str) -> list[str]:
    return [w for w in (limitation_warning(analysis, platform), duration_warning(analysis, prompt, platform)) if w]


_QUOTED = re.compile(r"(?:^|(?<=[\s:(]))(?:'([^']{3,}?)'|\"([^\"]{3,}?)\"|«\s*([^»]{3,}?)\s*»|“([^”]{3,}?)”)(?=$|[\s.,;:!?)])")


def spoken_words(prompt: str) -> str:
    """The words the user wants spoken, when they quoted them ("Voiceover: 'Night falls. You stay.'")."""
    parts = [next(g for g in m.groups() if g) for m in _QUOTED.finditer(prompt)]
    return " ".join(p.strip() for p in parts if p.strip())
