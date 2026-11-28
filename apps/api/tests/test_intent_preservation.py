"""Intent preservation: the optimized prompt asks for the deliverable the user asked for, in every mode.

Regression for live testing, where "Build a SaaS dashboard for managing AI subscriptions." came back as a
request for a feature specification (Quick) and a product specification with a questions section (Deep).
The fix is general (an action model, a contract in the compile prompt, deterministic checks), so the tests
cover every action class in English, French, Arabic and Darija, not one prompt.
"""

import json
from pathlib import Path

import pytest

from app.engine import architect
from app.engine.intent import ACTIONS, analyze
from app.engine.local import compile_local
from app.engine.pipeline import run
from app.engine.router import route
from app.engine.schemas import OptimizeRequest
from app.engine.validation import split_questions, validate
from tests.conftest import FakeProvider
from tests.test_pipeline import compile_payload, eval_payload

CASES = json.loads((Path(__file__).resolve().parents[3] / "evaluations" / "cases_intent.json").read_text("utf-8"))
SAAS = "Build a SaaS dashboard for managing AI subscriptions."


def hard_codes(original: str, optimized: str) -> list[str]:
    return [i.code for i in validate(original, optimized, analyze(original)).hard]


# ── the action model ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["id"])
def test_every_labelled_case_gets_its_action_and_policy(case):
    a = analyze(case["prompt"])
    assert a.action == case["expected"]
    assert a.execution_policy == ("ask_first" if case.get("blocked") else "proceed")


def test_the_labelled_set_covers_every_action_in_every_language():
    seen = {(c["expected"], c["lang"]) for c in CASES["cases"]}
    assert {(a, lang) for a in ACTIONS for lang in ("en", "fr", "ar", "ary")} <= seen


@pytest.mark.parametrize(
    ("prompt", "action"),
    [
        # A generic verb takes its class from what it acts on.
        ("Create a logo for my bakery", "design"),
        ("Write a business plan for a food truck", "planning"),
        ("Create a website for my dental clinic", "execution"),
        ("Write a Python script that renames photos by date", "execution"),
        ("Make a weekly meal plan for a vegetarian", "planning"),
        ("Fais une analyse SWOT de mon entreprise de livraison", "analysis"),
        ("Écris un e-mail à mon propriétaire pour signaler une fuite", "generation"),
        # The earliest action wins: the dashboard is built, the churn analysis is a feature of it.
        ("Build a dashboard to analyse churn", "execution"),
        # A noun that is also a verb counts only where a verb goes.
        ("My plan is to open a café. Write an Instagram post announcing it.", "generation"),
        ("Can you explain my plan to my team in an email?", "explanation"),
        # No verb: the object decides; a bare question asks for an explanation.
        ("I need a landing page for my yoga studio", "execution"),
        ("bghit logo l hanout dyali", "design"),
        ("What is a vector database?", "explanation"),
        # A reported fault, with or without a verb, asks for a fix (seen live: it was read as "build an app").
        ("تطبيق Flutter الخاص بي يتوقف عند فتح الكاميرا. ساعدني في حل المشكلة دون تحديث الإصدار.", "debugging"),
        ("My Flutter app crashes when I open the camera", "debugging"),
        ("l'application ma khdamch mn ba3d l update", "debugging"),
        ("Build an error-tracking dashboard for my team", "execution"),
        ("Write an email apologising for the bug in our app", "generation"),
    ],
)
def test_generic_verbs_and_objects(prompt, action):
    assert analyze(prompt).action == action


def test_the_users_own_verb_is_kept_as_written():
    assert analyze(SAAS).action_verb == "Build"
    assert analyze("sawbli chi application dyal todo list b React").action_verb == "sawbli"


@pytest.mark.parametrize(
    ("prompt", "blocked"),
    [
        ("Fix my code.", ["the code"]),
        ("Translate my CV into English", ["the CV"]),
        ("Résume ce document.", ["the document"]),
        ("ترجم هذا النص إلى الإنجليزية", ["the text"]),
        ("sle7 liya had l code", ["the code"]),
        # The content is there: nothing blocks.
        ("Fix this error in my React component: TypeError: Cannot read properties of undefined (reading 'map').", []),
        ("Summarize this article: " + "Fès is known for its medina and its tanneries. " * 3, []),
        ("Fix my code:\n```python\nprint(1/0)\n```", []),
        # Only actions that work on given input can be blocked by it.
        ("Write a letter to my landlord", []),
    ],
)
def test_missing_required_input_is_detected(prompt, blocked):
    assert analyze(prompt).blocking_inputs == blocked


def test_skill_routing_still_uses_the_old_task_type():
    # The action is new; routing keeps task_type, so the routing sets are unchanged.
    a = analyze(SAAS)
    assert a.task_type == "create" and a.action == "execution"


# ── the contract in the compile prompt ───────────────────────────────────────


def test_the_contract_names_the_action_the_deliverable_and_the_forbidden_stand_ins():
    c = architect.intent_contract(analyze(SAAS), "chatgpt")
    assert 'Primary action: execution (the user wrote "Build")' in c
    assert "runnable code" in c and "specification" in c
    assert "Execution policy: proceed" in c and "decide it as an expert would" in c
    # The stand-ins are a rule for the compiler, phrased so the model doesn't copy them into the prompt.
    assert "A rule for you, not text for the prompt" in c
    assert "must NOT" not in c and "do the work now" not in c


def test_missing_input_gives_one_policy_never_both():
    c = architect.intent_contract(analyze("Fix my code."), "chatgpt")
    assert "Execution policy: ask_first" in c and "[paste the code here]" in c
    assert "sensible defaults" not in c


def test_no_rule_offers_both_asking_and_proceeding():
    system, _ = architect.compile_messages(SAAS, analyze(SAAS), [], "quick", "chatgpt", None, None)
    assert "either ask about it in clarifying_questions or tell the target assistant" not in system
    # Defaults are decided by the compiler and written into the prompt; the assistant is never told to pick them.
    assert "state them in one line" not in system and "tell the assistant to choose sensible defaults" not in system
    assert "remarks about questions," in system  # rule 7: no notes about questions or assumptions in the prompt


@pytest.mark.parametrize(
    ("platform", "expected"),
    [
        ("chatgpt", "Create the image itself."),
        ("gemini", "Create the image itself."),
        ("claude", "Give it as clean SVG code in an artifact"),  # a logo is vector work
        ("generic", ""),  # unknown platform: no claim either way
        ("perplexity", "Create the image itself."),  # image generation documented on 2026-11-26
    ],
)
def test_the_deliverable_fits_what_the_platform_can_hand_back(platform, expected):
    line = architect.platform_capability(analyze("Design a logo for my coffee brand Atlas Brew."), platform)
    assert (expected in line) if expected else line == ""


def test_code_goes_to_the_platforms_canvas_when_it_has_one():
    assert "artifact" in architect.platform_capability(analyze(SAAS), "claude")
    assert architect.platform_capability(analyze(SAAS), "deepseek") == ""


# ── deterministic checks ─────────────────────────────────────────────────────

LIVE_QUICK = (
    "Build a SaaS dashboard for managing AI subscriptions. Please provide a detailed feature specification, "
    "including necessary components for managing AI subscriptions (e.g., billing, usage tracking, renewal dates)."
)
LIVE_DEEP = (
    "## Objective\nBuild a SaaS dashboard for managing AI subscriptions.\n\n## Approach\n1. Define user roles.\n"
    "2. List core features and screens.\n\n## Output\nProvide a structured product specification with headings "
    "for each section above."
)
FASTAPI = "Develop a REST API in FastAPI for a todo app that includes authentication."
FASTAPI_GOOD = (
    "## Objective\nBuild a REST API in FastAPI for a todo app with authentication.\n\n## Approach\n1. Define the "
    "todo and user models.\n2. Implement CRUD endpoints.\n\n## Output\nProvide complete, runnable Python code "
    "organized by module (main.py, models.py), with setup and run instructions."
)


@pytest.mark.parametrize(
    ("original", "optimized"),
    [
        (SAAS, LIVE_QUICK),  # the live Quick result
        (SAAS, LIVE_DEEP),  # the live Deep result
        (
            "Développe une application web pour réserver des terrains de padel à Casablanca.",
            "Rédige un cahier des charges détaillé pour une application web de réservation de terrains de padel à Casablanca.",
        ),
        ("برمج لي موقعا بسيطا لعرض قائمة مطعمي في مراكش", "قدم مواصفات مفصلة لموقع بسيط يعرض قائمة مطعم في مراكش."),
        ("Design a logo for my coffee brand Atlas Brew.", "Write a creative brief for a logo for Atlas Brew."),
        (
            "Write a cover letter for a junior data analyst job at OCP in Casablanca.",
            "Give me an outline for a cover letter for a junior data analyst job at OCP in Casablanca.",
        ),
    ],
)
def test_a_stand_in_for_the_deliverable_is_a_hard_issue(original, optimized):
    assert "intent_downgraded" in hard_codes(original, optimized)


@pytest.mark.parametrize(
    ("original", "optimized"),
    [
        (FASTAPI, FASTAPI_GOOD),
        # A short spec is fine as support when the build is still what is asked for.
        (
            SAAS,
            "Build a SaaS dashboard for managing AI subscriptions. Start with a short feature list, then write "
            "the complete code (Next.js), with setup steps.",
        ),
        # The user asked for the specification: nothing was downgraded.
        (
            "Write a specification for a SaaS dashboard for managing AI subscriptions.",
            "Write a specification for a SaaS dashboard for managing AI subscriptions: users, features, data model.",
        ),
        (
            "Plan a 3-month launch for my mobile app.",
            "Plan a 3-month launch for my mobile app: weekly milestones, channels, and owners.",
        ),
    ],
)
def test_the_real_deliverable_passes(original, optimized):
    codes = hard_codes(original, optimized)
    assert "intent_downgraded" not in codes and "unneeded_questions" not in codes


@pytest.mark.parametrize(
    ("original", "optimized"),
    [
        (
            "Analyze why 40% of our users cancel after the first month.",
            "Analyze why 40% of our users cancel after the first month. Please specify what data is available for "
            "analysis and what the goal of this analysis is.",
        ),
        (
            "Compare PostgreSQL et MongoDB pour une application de réservation.",
            "Compare PostgreSQL et MongoDB pour une application de réservation. Avant de commencer, pose-moi des "
            "questions sur le volume de données.",
        ),
        (
            "اشرح لي الفرق بين الذكاء الاصطناعي والتعلم الآلي",
            "اسألني أولا عن مستواي ثم اشرح لي الفرق بين الذكاء الاصطناعي والتعلم الآلي",
        ),
    ],
)
def test_questions_first_when_nothing_is_missing_is_a_hard_issue(original, optimized):
    assert "unneeded_questions" in hard_codes(original, optimized)


@pytest.mark.parametrize(
    ("original", "optimized"),
    [
        # Seen in the after-change benchmark: both were flagged before negation was handled.
        (
            "Fix this error in my React component: TypeError: Cannot read properties of undefined (reading 'map').",
            "Fix the TypeError in my React component.\n\n### Constraints\n- Do not ask clarifying questions before "
            "fixing.\n\n### Output\nThe corrected component, so that reading 'map' of undefined no longer throws.",
        ),
        (
            "Plan a 3-month launch for my mobile app.",
            "Plan a 3-month launch for my mobile app. Assume a consumer app, state it in one line and proceed.\n"
            "- Do not ask questions or wait for confirmation.",
        ),
        (
            "Compare PostgreSQL et MongoDB pour une application de réservation.",
            "Compare PostgreSQL et MongoDB pour une application de réservation. Ne me pose pas de questions.",
        ),
    ],
)
def test_telling_the_assistant_not_to_ask_is_not_asking(original, optimized):
    assert hard_codes(original, optimized) == []


def test_a_request_inside_drafted_content_is_not_a_question_to_the_user():
    # Seen in the holdout run: the email asks its recipient to confirm, the prompt asks nothing of the user.
    original = "Rédige un e-mail à M. Haddad pour confirmer la réunion du 14 décembre."
    optimized = (
        "Objet : Réunion du 14 décembre\n\nBonjour Monsieur Haddad,\n\nMerci de confirmer votre présence ou de "
        "me préciser vos disponibilités. Veuillez indiquer l'heure qui vous convient.\n\nCordialement"
    )
    assert "unneeded_questions" not in hard_codes(original, optimized)


def test_asking_for_missing_input_is_right_when_it_is_missing():
    codes = hard_codes("Fix my code.", "Fix my code: [paste the code here]. If the code isn't above, ask me for it.")
    assert "unneeded_questions" not in codes and "contradictory_instructions" not in codes


def test_the_user_may_ask_for_questions_themself():
    original = "Ask me questions before you write my CV."
    assert "unneeded_questions" not in hard_codes(original, "Ask me questions first, then write my CV.")


@pytest.mark.parametrize(
    "optimized",
    [
        "Fix my code. Ask me clarifying questions first. If I don't answer, assume sensible defaults and proceed.",
        "Corrige mon code. Pose-moi des questions avant de commencer, sinon fais des hypothèses et continue.",
    ],
)
def test_asking_first_and_assuming_in_one_prompt_is_contradictory(optimized):
    assert "contradictory_instructions" in hard_codes("Fix my code.", optimized)


def test_without_an_analysis_the_intent_checks_do_not_run():
    assert not [i for i in validate(SAAS, LIVE_QUICK).hard if i.code == "intent_downgraded"]


# ── questions never ride inside the prompt ───────────────────────────────────


@pytest.mark.parametrize(
    "optimized",
    [
        "## Objective\nBuild it.\n\n## Clarifying questions\n1. Which stack?\n2. Which users?\n\n## Output\nCode.",
        "<objective>\nBuild it.\n</objective>\n<clarifying_questions>\n- Which stack?\n- Which users?\n</clarifying_questions>",
        "## Objectif\nConstruis-la.\n\n## Questions de clarification\n- Quelle stack ?\n- Quels utilisateurs ?",
    ],
)
def test_a_questions_section_moves_out_of_the_prompt(optimized):
    text, questions = split_questions(optimized, SAAS)
    assert len(questions) == 2 and "stack" in questions[0]
    assert "stack" not in text and "Build" in text or "Construis" in text


def test_a_questions_section_the_user_wrote_is_kept():
    original = "Turn these into a quiz.\n\n## Questions\n1. What is DNS?"
    assert split_questions("Make a quiz.\n\n## Questions\n1. What is DNS?", original)[1] == []


# ── the same guarantee in Quick, Deep and Auto ───────────────────────────────


@pytest.mark.parametrize("mode", ["quick", "deep", "auto"])
async def test_a_downgraded_compile_is_repaired_in_every_mode(registry, mode):
    fixed = "Build a SaaS dashboard for managing AI subscriptions now: the complete code, with setup steps."
    payloads = [compile_payload(LIVE_QUICK, []), {"optimized_prompt": fixed, "improvements": []}]
    if mode == "deep":
        payloads.append(eval_payload(9))
    fake = FakeProvider(payloads)
    res = (await run(OptimizeRequest(prompt=SAAS, mode=mode, platform="chatgpt"), registry, fake, 2)).response
    assert "<intent_contract>" in fake.calls[0]["system"]
    assert "<intent_contract>" in fake.calls[1]["system"]  # the repair keeps the same contract
    assert "intent_downgraded" in res.validation.fixed
    assert res.optimized == fixed and res.validation.status == "repaired"


@pytest.mark.parametrize("mode", ["quick", "deep", "auto"])
async def test_questions_inside_the_compiled_prompt_go_to_the_question_list_in_every_mode(registry, mode):
    with_questions = (
        "## Objective\nBuild a SaaS dashboard for managing AI subscriptions: the complete code.\n\n"
        "## Clarifying questions\n- Which payment provider do you use?"
    )
    payloads = [compile_payload(with_questions, [])] + ([eval_payload(9)] if mode == "deep" else [])
    res = (await run(OptimizeRequest(prompt=SAAS, mode=mode), registry, FakeProvider(payloads), 2)).response
    assert "Clarifying questions" not in res.optimized and "payment provider" not in res.optimized
    assert "Which payment provider do you use?" in res.clarifying_questions


async def test_deep_refinement_never_brings_back_a_downgrade(registry):
    fake = FakeProvider(
        [
            compile_payload("Build a SaaS dashboard for managing AI subscriptions: the complete code.", []),
            eval_payload(5),
            {"optimized_prompt": LIVE_DEEP, "improvements": []},  # a "better" score would not be worth it
        ]
    )
    res = (await run(OptimizeRequest(prompt=SAAS, mode="deep"), registry, fake, 1)).response
    assert "specification" not in res.optimized


# ── the local engine keeps the same guarantees ───────────────────────────────


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["id"])
@pytest.mark.parametrize("style", ["professional", "advanced"])
def test_the_local_engine_never_downgrades_or_contradicts(registry, case, style):
    a = analyze(case["prompt"])
    skills = route(registry, case["prompt"], a, style)
    optimized, *_ = compile_local(case["prompt"], a, skills, style, case["platform"], None)
    codes = [i.code for i in validate(case["prompt"], optimized, a).hard]
    assert not {"intent_downgraded", "unneeded_questions", "contradictory_instructions"} & set(codes)
    assert "otherwise state your assumption and proceed" not in optimized


def test_the_local_engine_asks_only_for_what_blocks_the_work(registry):
    a = analyze("Fix my code.")
    optimized, _, _, questions = compile_local(
        "Fix my code.", a, route(registry, "Fix my code.", a, "quick"), "quick", "chatgpt", None
    )
    assert "[paste the code here]" in optimized and "Don't guess it." in optimized
    assert questions == ["Paste the code you want worked on."]


def test_the_local_engine_states_the_deliverable_in_quick_mode_too(registry):
    a = analyze(SAAS)
    optimized, *_ = compile_local(SAAS, a, route(registry, SAAS, a, "quick"), "quick", "chatgpt", None)
    assert "complete, runnable code" in optimized


@pytest.mark.parametrize("case", [c for c in CASES["cases"] if not c.get("blocked")], ids=lambda c: c["id"])
def test_local_guidance_is_addressed_to_the_assistant_not_written_as_ask(registry, case):
    # Seen in a benchmark fallback: "Ask for the minimal fix first" was judged as asking the user first.
    a = analyze(case["prompt"])
    optimized, *_ = compile_local(case["prompt"], a, route(registry, case["prompt"], a, "advanced"), "advanced", "chatgpt", None)
    assert "- Ask " not in optimized
