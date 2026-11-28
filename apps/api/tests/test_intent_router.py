import pytest

from app.engine.intent import analyze, detect_language
from app.engine.router import route


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("Create an ad for my perfume brand.", "en"),
        ("Rédige une publicité pour mon parfum de luxe", "fr"),
        ("اكتب إعلانا لعطر فاخر", "ar"),
        ("بغيت إعلان ديال العطر ديالي", "ary"),
        ("bghit i3lan dyal l3etr dyali, 3afak", "ary"),
    ],
)
def test_language_detection(text, lang):
    assert detect_language(text) == lang


@pytest.mark.parametrize(
    ("text", "task"),
    [
        ("Create an ad for my perfume brand.", "create"),
        ("fix this python error KeyError when parsing json", "fix"),
        ("summarize this article in 5 bullet points", "summarize"),
        ("create a complete launch plan for my mobile app", "plan"),
        ("compare these three laptops in a table", "analyze"),
    ],
)
def test_task_type(text, task):
    assert analyze(text).task_type == task


def test_constraints_extracted_verbatim():
    a = analyze("Write a bio, max 100 words, without emojis, in French")
    joined = " | ".join(a.constraints).lower()
    assert "max 100 words" in joined
    assert "without emojis" in joined
    assert "in french" in joined


def test_perfume_ad_routes_marketing_skills(registry):
    prompt = "Create an ad for my perfume brand."
    ids = {r.skill.id for r in route(registry, prompt, analyze(prompt), "professional")}
    assert {"marketing.copywriting", "marketing.advertising-strategy", "marketing.brand-strategy"} <= ids
    assert "development.debugging" not in ids
    assert {"core.intent-analysis", "core.prompt-architecture", "core.context-engineering"} <= ids


def test_quick_mode_caps_domain_skills(registry):
    prompt = "Create an ad for my perfume brand."
    routed = route(registry, prompt, analyze(prompt), "quick")
    assert sum(r.skill.meta.category != "core" for r in routed) <= 2


def test_unrelated_prompt_activates_no_domain_skills(registry):
    prompt = "What is the capital of Peru?"
    routed = route(registry, prompt, analyze(prompt), "professional")
    assert all(r.skill.meta.category == "core" for r in routed)


def test_disabled_and_pinned(registry):
    prompt = "Create an ad for my perfume brand."
    routed = route(
        registry, prompt, analyze(prompt), "professional", pinned=["research.deep-research"], disabled=["marketing.copywriting"]
    )
    ids = {r.skill.id for r in routed}
    assert "marketing.copywriting" not in ids
    assert "research.deep-research" in ids


def test_dependencies_are_added(registry):
    prompt = "do a market study for a meal-kit delivery startup in Casablanca"
    ids = {r.skill.id for r in route(registry, prompt, analyze(prompt), "professional")}
    assert "business.market-research" in ids
    assert "research.deep-research" in ids  # declared dependency


def test_multilingual_routing(registry):
    for prompt in ("Rédige une publicité pour mon parfum de luxe", "اكتب إعلانا لعطر فاخر", "bghit i3lan dyal l3etr"):
        ids = {r.skill.id for r in route(registry, prompt, analyze(prompt), "professional")}
        assert "marketing.copywriting" in ids or "marketing.advertising-strategy" in ids, prompt
