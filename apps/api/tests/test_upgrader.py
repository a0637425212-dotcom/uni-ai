"""Phases 2 and 3: the adaptive prompt upgrader and creative intelligence.

Same idea, better prompt, better result. The format follows the request (prose for media and copy, sections
only for multi-part builds), the deliverable is the thing itself, and the local fallback enriches the same way
the AI engine is told to: the user's sentence kept word for word, plus expert detail for what they left open.
"""

import re

import pytest

from app.engine import architect, formats, pipeline
from app.engine.evaluator import CRITERIA, heuristic_evaluation
from app.engine.intent import analyze, contains
from app.engine.local import compile_local
from app.engine.providers import NullProvider
from app.engine.router import route
from app.engine.schemas import OptimizeRequest
from app.engine.validation import quality_issues
from tests.conftest import FakeProvider
from tests.test_pipeline import compile_payload

IMAGE = "Generate a 16:9 image of a lighthouse on a cliff during a storm, oil painting style."
VIDEO_FR = "Crée une vidéo au format 9:16 de 10 secondes d'un verre de thé à la menthe versé de haut."
MOTION = "Animate my logo reveal for a 5-second intro."
VOICE = "Voiceover for my perfume ad: 'Night falls. You stay.'"
COPY_FR = "Rédige une publicité LinkedIn pour Velo Rif, un service de vélos électriques pour entreprises."
POSTER_FR = "Crée une affiche illustrée pour un concert de jazz à Essaouira, style rétro années 60."
SAAS = "Build a React + TypeScript date-range picker with two months side by side and full keyboard support."
HEADING = re.compile(r"(?m)^(?:#{1,6}\s|<[a-z_]+>)")


@pytest.mark.parametrize(
    ("prompt", "modality", "deliverable"),
    [
        (IMAGE, "image", "image"),
        (VIDEO_FR, "video", "video"),
        (MOTION, "motion", "animation"),
        (VOICE, "audio", "audio"),
        (COPY_FR, "text", "advertisement"),
        (POSTER_FR, "image", "image"),
        (SAAS, "code", "code"),
        ("Design a logo for my coffee shop", "image", "logo"),
        ("Write a script for my YouTube video about budgeting", "text", "video script"),
        ("Write a Python script that renames files", "code", "code"),
        ("Write an Instagram caption for my photo of the beach", "text", "social media post"),
        ("Design a landing page for my SaaS", "code", "code"),
        ("automatiser le renommage de mes photos par date", "code", "code"),
        ("Write a short summary of this video for my team", "text", "summary"),
    ],
)
def test_modality_and_deliverable(prompt, modality, deliverable):
    a = analyze(prompt)
    assert (a.modality, a.deliverable) == (modality, deliverable)


def test_old_deliverable_labels_are_gone():
    for p in (IMAGE, "Make a video of my café", "Design a logo for my bakery"):
        assert analyze(p).deliverable not in ("image prompt", "video script", "logo concept")


def test_a_prompt_request_is_detected_and_kept():
    a = analyze("Write me a Midjourney prompt for a cat astronaut")
    assert a.wants_prompt and a.deliverable == "prompt"
    assert not analyze(IMAGE).wants_prompt
    assert not analyze("Generate an image of a cat, not a prompt").wants_prompt
    assert "ready-to-paste prompt" in architect.intent_contract(a, "chatgpt")
    assert architect.platform_capability(a, "chatgpt") == ""


def test_fix_on_text_is_a_rewrite_not_debugging(registry):
    a = analyze("Fix the grammar in my email")
    assert a.action == "transformation" and a.modality == "text"
    ids = {r.skill.id for r in route(registry, "Fix the grammar in my email", a, "professional")}
    assert "development.debugging" not in ids
    assert analyze("Fix this error in my React app").action == "debugging"


@pytest.mark.parametrize(
    ("prompt", "policy"),
    [
        (IMAGE, formats.PROSE),
        (VIDEO_FR, formats.PROSE),
        (MOTION, formats.PROSE),
        (VOICE, formats.PROSE),
        (COPY_FR, formats.PROSE_DELIVERABLE),
        ("Explain how DNS works", formats.PROSE),
        (SAAS, formats.STRUCTURED),
        ("Plan a three-month launch for my mobile app", formats.STRUCTURED),
        ("Write an ad\nChannel: Instagram\nTone: warm", formats.STRUCTURED),
    ],
)
def test_format_policy_follows_the_request(prompt, policy):
    assert formats.format_policy(analyze(prompt), "chatgpt") == policy


def test_compiler_gets_the_format_and_a_positive_contract():
    a = analyze(IMAGE)
    system, user = architect.compile_messages(IMAGE, a, [], "quick", "claude", None, None)
    assert "Format: prose" in system and "XML-style" not in system
    assert "Depth: quick" in system
    assert "prompt upgrader" in system and "same idea" in system
    assert '"modality": "image"' in user and '"format": "prose"' in user
    for phrase in ("do the work now.", "state them in one line", "must NOT"):
        assert phrase not in architect.intent_contract(a, "claude")
    system, _ = architect.compile_messages(SAAS, analyze(SAAS), [], "advanced", "claude", None, None)
    assert "Format: structured" in system and "XML-style tags" in system and "Depth: deep" in system


def test_quick_uses_its_own_style_and_core_set(registry):
    assert pipeline.STYLE["quick"] == "quick"
    routed = route(registry, IMAGE, analyze(IMAGE), "quick")
    core = {r.skill.id for r in routed if r.skill.meta.category == "core"}
    assert core == {"core.intent-analysis"}
    deep_core = {r.skill.id for r in route(registry, IMAGE, analyze(IMAGE), "advanced") if r.skill.meta.category == "core"}
    assert "core.task-decomposition" not in deep_core and "core.clarification" not in deep_core
    plan = "Create a complete launch plan for my mobile app"
    assert "core.task-decomposition" in {r.skill.id for r in route(registry, plan, analyze(plan), "advanced")}


@pytest.mark.parametrize(
    ("prompt", "platform", "warns"),
    [
        ("Generate a photo of a perfume bottle on black glass", "claude", True),
        ("Design a logo for my coffee shop", "claude", False),  # vector work: SVG in an artifact
        (VIDEO_FR, "chatgpt", True),
        (VIDEO_FR, "gemini", False),
        (MOTION, "claude", True),
        (IMAGE, "chatgpt", False),
        (IMAGE, "generic", False),  # unknown capability: no claim
        ("Write me a Midjourney prompt for a cat", "claude", False),
    ],
)
def test_limitation_warnings(prompt, platform, warns):
    assert bool(formats.limitation_warning(analyze(prompt), platform)) is warns


def test_the_limitation_is_a_warning_never_prompt_text():
    a = analyze("Generate a photo of a perfume bottle on black glass")
    assert architect.platform_capability(a, "claude") == ""
    assert "Give it as clean SVG code in an artifact" in architect.platform_capability(
        analyze("Design a logo for my coffee shop"), "claude"
    )


async def test_pipeline_shows_the_limitation_in_warnings(registry):
    res = (await pipeline.run(OptimizeRequest(prompt=VIDEO_FR, platform="claude"), registry, NullProvider(), 2)).response
    assert any("can't generate video" in w for w in res.warnings)
    assert "can't" not in res.optimized


async def test_ai_quick_compile_uses_quick_depth(registry):
    fake = FakeProvider([compile_payload("Generate a 16:9 oil painting of a lighthouse...", [])])
    await pipeline.run(OptimizeRequest(prompt=IMAGE, mode="quick", platform="chatgpt"), registry, fake, 2)
    assert "Depth: quick" in fake.calls[0]["system"] and "Format: prose" in fake.calls[0]["system"]


def test_rubric_rewards_results_not_sections():
    keys = {k for k, _ in CRITERIA}
    assert {"result_quality", "expert_enrichment", "no_meta"} <= keys
    assert not {"context_completeness", "output_definition"} & keys
    a = analyze(IMAGE)
    meta = heuristic_evaluation(IMAGE, IMAGE + " State your assumptions and do the work now.", a, 1)
    clean = heuristic_evaluation(IMAGE, IMAGE + " Thick impasto brushwork, slate-grey waves, a warm beam.", a, 1)
    by = lambda e: {c.key: c.score for c in e.criteria}  # noqa: E731
    assert by(meta)["no_meta"] < by(clean)["no_meta"]
    assert by(clean)["expert_enrichment"] > 4


def _local(registry, prompt, platform, mode="advanced"):
    a = analyze(prompt)
    out, _, _, questions = compile_local(prompt, a, route(registry, prompt, a, mode), mode, platform, None)
    return a, out, questions


@pytest.mark.parametrize(
    ("prompt", "platform"),
    [
        (IMAGE, "chatgpt"),
        (VIDEO_FR, "gemini"),
        (MOTION, "claude"),
        (VOICE, "generic"),
        (COPY_FR, "claude"),
        (POSTER_FR, "chatgpt"),
    ],
)
@pytest.mark.parametrize("mode", ["quick", "advanced"])
def test_local_upgrade_is_natural_prose(registry, prompt, platform, mode):
    a, out, _ = _local(registry, prompt, platform, mode)
    assert out.startswith(prompt.rstrip("."))  # the user's sentence, word for word
    assert not HEADING.search(out)
    for leaked in ("Deliver:", "I haven't specified", "image prompt", "do the work now", "sensible default"):
        assert leaked not in out
    assert not quality_issues(prompt, out, a)


# Regression (found 2026-11-27): naming the website the media is for turned an image request into a code request.
@pytest.mark.parametrize(
    ("prompt", "modality"),
    [
        ("A product photo of a ceramic coffee mug on a wooden table for my shop's website, morning light", "image"),
        ("Generate an image for my website: a calm mountain lake at dawn", "image"),
        ("Hero image for our landing page, a calm mountain lake at dawn", "image"),
        ("Make a video for my website homepage showing our coffee being poured", "video"),
        (
            "Une photo produit d'une tasse en céramique sur une table en bois pour le site web de ma boutique, lumière du matin",
            "image",
        ),
        ("Crée une image pour mon site web : un lac de montagne à l'aube", "image"),
        ("Une vidéo pour la page d'accueil de notre site web, du café versé au ralenti", "video"),
    ],
)
def test_media_for_a_website_stays_media(registry, prompt, modality):
    a, out, _ = _local(registry, prompt, "nano_banana" if modality == "image" else "kling")
    assert (a.action, a.modality, a.deliverable) == ("generation", modality, modality)
    for code_words in ("runnable", "code", "fichiers", "files"):
        assert code_words not in out.replace(prompt, "")


@pytest.mark.parametrize(
    "prompt",
    [
        "Create a website for my bakery",
        "Crée un site web pour ma boulangerie",
        "Build a landing page with a hero image and a pricing table",
        "Create an image gallery website",
        "Crée une application de retouche photo",
    ],
)
def test_a_website_or_app_is_still_code(prompt):
    a = analyze(prompt)
    assert (a.action, a.modality) == ("execution", "code")


def test_local_enrichment_adds_expertise_for_what_was_left_open(registry):
    _, out, _ = _local(registry, IMAGE, "chatgpt")
    assert len(out) > len(IMAGE) * 2 and "focal point" in out and out.endswith("Create the image itself.")
    lit = "Generate an image of a lighthouse at golden hour with a warm palette."
    _, out, _ = _local(registry, lit, "chatgpt")
    assert "light source" not in out and "palette" not in out.replace(lit, "")  # the user covered both


def test_local_french_stays_french(registry):
    _, out, _ = _local(registry, VIDEO_FR, "gemini")
    assert "travelling" in out and out.endswith("Génère la vidéo elle-même.")
    _, out, _ = _local(registry, COPY_FR, "claude")
    assert "Donne la version finale du texte publicitaire" in out and "advertisement" not in out


def test_local_voiceover_keeps_the_words_and_skips_copy_defaults(registry):
    _, out, _ = _local(registry, VOICE, "generic")
    assert "'Night falls. You stay.'" in out
    assert "call to action" not in out and "hook" not in out
    assert "pause" in out or "voice" in out


def test_local_structure_only_for_builds_and_blocked_input_keeps_its_placeholder(registry):
    _, out, questions = _local(registry, SAAS, "claude")
    assert "<instructions>" in out and "keyboard" in out and "<objective>" not in out
    assert not any("framework" in q for q in questions)  # React was given
    _, out, _ = _local(registry, "Fix my code", "chatgpt")
    assert "[paste the code here]" in out and "ask me for it" in out


def test_routing_matches_plurals_and_skips_direction_for_a_single_image(registry):
    assert contains("write three headlines for my bakery", "headline")
    assert contains("a short video", "videos")
    assert not contains("address the class", "clas")
    p = "Describe a cinematic poster for a jazz night in Essaouira, warm color palette, 2:3."
    ids = {r.skill.id for r in route(registry, p, analyze(p), "professional")}
    assert "creative.image-generation" in ids and "creative.creative-direction" not in ids
    s = "Write a script for my YouTube video about budgeting"
    assert "development.scripting-automation" not in {r.skill.id for r in route(registry, s, analyze(s), "professional")}


@pytest.mark.parametrize(
    ("prompt", "skill"),
    [
        (VIDEO_FR, "creative.video-generation"),
        (MOTION, "creative.motion-design"),
        (VOICE, "creative.audio-voice"),
        (POSTER_FR, "creative.image-generation"),
    ],
)
def test_new_creative_skills_route(registry, prompt, skill):
    assert skill in {r.skill.id for r in route(registry, prompt, analyze(prompt), "professional")}
