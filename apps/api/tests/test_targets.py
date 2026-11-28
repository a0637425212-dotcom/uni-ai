"""Phase 4: target profiles come from targets.json, and only what the vendor's page states becomes a claim."""

import json
import re
import typing
from pathlib import Path

import pytest

from app.engine import architect, formats, pipeline
from app.engine.adapters import CLAIM_BASIS, TARGETS_FILE, load_targets, profile_for
from app.engine.intent import analyze
from app.engine.local import compile_local
from app.engine.providers import NullProvider
from app.engine.router import route
from app.engine.schemas import OptimizeRequest, PlatformId
from tests.conftest import FakeProvider
from tests.test_pipeline import compile_payload

ROOT = Path(__file__).resolve().parents[3]
PLATFORM_IDS = typing.get_args(PlatformId)
NEW = ("nano_banana", "kling", "higgsfield", "elevenlabs")
VOICE = "Voiceover for my perfume ad: 'Night falls. You stay.'"
IMAGE = "Generate a 16:9 image of a lighthouse on a cliff during a storm, oil painting style."


def test_every_platform_has_a_profile_and_new_ones_are_documented():
    targets = load_targets()
    assert set(PLATFORM_IDS) <= set(targets)
    for tid in NEW:
        assert targets[tid].documented and targets[tid].dedicated


def test_only_page_facts_become_claims():
    raw = json.loads(TARGETS_FILE.read_text(encoding="utf-8"))["targets"]
    assert raw["veo"]["durations_s"]["basis"] == "page_summary"
    assert profile_for("veo").durations_s is None  # a summary is not a claim
    assert raw["kling"]["prompt_format"]["basis"] == "examples"
    assert profile_for("kling").prompt_format is None
    assert profile_for("midjourney").creates_images is None  # blocked stays unknown, not False
    for tid in PLATFORM_IDS:
        for name, fact in profile_for(tid).facts.items():
            if fact.basis in CLAIM_BASIS:
                assert fact.source and fact.verified_on, f"{tid}.{name} has no source or date"


def test_undocumented_assistants_make_no_claims():
    for tid in ("deepseek", "mistral", "generic"):
        p = profile_for(tid)
        assert not p.documented
        assert (p.creates_images, p.creates_video, p.creates_audio, p.code_canvas) == (None, None, None, "")
        assert formats.limitation_warning(analyze("Generate a photo of a red bicycle"), tid) == ""


def test_profiles_follow_the_docs():
    assert profile_for("claude").section_style == "xml"  # prompt_format xml_tags
    assert profile_for("chatgpt").code_canvas == "a code block"  # no side panel named Canvas in the docs
    assert profile_for("perplexity").has_web_access
    assert profile_for("elevenlabs").prompt_format == formats.AUDIO_TAGS
    assert profile_for("gemini").durations_s == (3, 10, "15 on the Ultra plan")
    build = analyze("Build a React + TypeScript date-range picker with two months side by side.")
    assert architect.platform_capability(build, "chatgpt") == "Put the complete code in a code block."


@pytest.mark.parametrize("tid", NEW)
def test_media_tools_get_no_capability_line(tid):
    a = analyze(IMAGE)
    assert architect.platform_capability(a, tid) == ""


@pytest.mark.parametrize(
    ("prompt", "tid", "warns"),
    [
        (IMAGE, "nano_banana", False),
        ("Write a LinkedIn post about our new bike service", "nano_banana", True),
        ("Write a LinkedIn post about our new bike service", "kling", True),
        (IMAGE, "elevenlabs", True),
        (VOICE, "elevenlabs", False),
        ("Animate my logo reveal for a 5-second intro.", "kling", False),  # motion is video
        (IMAGE, "higgsfield", False),
        ("Write me a Midjourney prompt for a cat", "nano_banana", False),  # a prompt request: no claim
    ],
)
def test_wrong_tool_for_the_request_warns(prompt, tid, warns):
    assert bool(formats.limitation_warning(analyze(prompt), tid)) is warns


@pytest.mark.parametrize(
    ("text", "seconds"),
    [
        ("a 20 seconds clip", 20),
        ("Crée une vidéo de 10 secondes", 10),
        ("Animate my logo reveal for a 5-second intro.", 5),
        ("a 1 minute video", 60),
        ("a 2.5s loop", 2.5),
        ("a video of my café", None),
        ("in 16:9", None),
    ],
)
def test_requested_seconds(text, seconds):
    assert formats.requested_seconds(text) == seconds


@pytest.mark.parametrize(
    ("seconds", "tid", "warns"),
    [
        (20, "kling", True),
        (10, "kling", False),
        (2, "kling", True),
        (12, "gemini", False),  # 15 on the Ultra plan
        (20, "gemini", True),
        (20, "grok", True),
        (10, "perplexity", True),
        (20, "higgsfield", False),  # per-model limits only: no single claim
        (20, "generic", False),
    ],
)
def test_duration_outside_the_documented_range_warns(seconds, tid, warns):
    prompt = f"Create a {seconds} seconds video of a glass of mint tea poured from high above."
    assert bool(formats.duration_warning(analyze(prompt), prompt, tid)) is warns


def test_elevenlabs_uses_its_own_syntax():
    a = analyze(VOICE)
    assert formats.format_policy(a, "elevenlabs") == formats.TARGET_SYNTAX
    assert formats.format_policy(a, "chatgpt") == formats.PROSE
    system, _ = architect.compile_messages(VOICE, a, [], "quick", "elevenlabs", None, None)
    assert "audio tags in square brackets" in system and "no SSML <break>" in system
    assert "Format: prose" not in system
    voice = analyze("Design a warm, low female voice for an audiobook narrator")
    assert voice.modality == "audio" and formats.spoken_words("Design a warm, low female voice") == ""


def test_media_tool_compile_carries_the_vendors_guidance():
    system, _ = architect.compile_messages(IMAGE, analyze(IMAGE), [], "quick", "nano_banana", None, None)
    assert "From Nano Banana's documentation: Describe the scene in full sentences" in system
    assert "Create the image itself" not in system


def test_local_engine_hands_elevenlabs_only_the_words(registry):
    a = analyze(VOICE)
    out, _, _, questions = compile_local(VOICE, a, route(registry, VOICE, a, "quick"), "quick", "elevenlabs", None)
    assert out == "Night falls. You stay." and not questions
    assert formats.spoken_words("«Bienvenue chez nous.» en voix off") == "Bienvenue chez nous."
    assert formats.spoken_words("Crée une vidéo d'un verre de thé") == ""


async def test_pipeline_adds_target_warnings_and_note(registry):
    res = (await pipeline.run(OptimizeRequest(prompt=VOICE, platform="elevenlabs"), registry, NullProvider(), 2)).response
    assert res.optimized == "Night falls. You stay."
    assert any("text to speech" in w for w in res.warnings)
    p = "Crée une vidéo au format 9:16 de 20 secondes d'un verre de thé versé de haut."
    res = (await pipeline.run(OptimizeRequest(prompt=p, platform="kling"), registry, NullProvider(), 2)).response
    assert any("3 to 15 seconds" in w for w in res.warnings) and "20 secondes" in res.optimized


async def test_ai_elevenlabs_result_with_tags_passes_validation(registry):
    fake = FakeProvider([compile_payload("[softly] Night falls... [whispers] You stay.", [])])
    res = (await pipeline.run(OptimizeRequest(prompt=VOICE, platform="elevenlabs", mode="quick"), registry, fake, 2)).response
    assert "Format: target syntax for ElevenLabs" in fake.calls[0]["system"]
    assert res.validation.status == "passed", res.validation.issues


@pytest.mark.parametrize(
    ("prompt", "skill"),
    [
        (VOICE, "creative.audio-voice"),  # found in the live Studio check: copy and ad skills took both Quick slots
        ("Create a 10-second video ad for my perfume brand", "creative.video-generation"),
        ("Design a poster ad for my perfume launch", "creative.image-generation"),
    ],
)
def test_quick_keeps_the_media_skill_for_a_media_request(registry, prompt, skill):
    assert skill in {r.skill.id for r in route(registry, prompt, analyze(prompt), "quick")}


def test_platform_ids_match_shared_types_and_studio():
    ts = (ROOT / "packages/shared/src/engine.ts").read_text(encoding="utf-8")
    block = ts.split("PLATFORM_IDS = [", 1)[1].split("] as const", 1)[0]
    assert tuple(re.findall(r'"([a-z_]+)"', block)) == PLATFORM_IDS
    studio = (ROOT / "apps/dashboard/src/app/(app)/studio/page.tsx").read_text(encoding="utf-8")
    assert set(re.findall(r'id: "([a-z_]+)"', studio)) == set(PLATFORM_IDS)
