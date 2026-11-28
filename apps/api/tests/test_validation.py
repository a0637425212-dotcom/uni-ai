"""Deterministic validation: one test per rule, plus the independent holdout set.

The holdout cases (evaluations/cases_validation_holdout.json) were written after the benchmark with
names that are not in the validator's gazetteer, so they test the generic rules, not tuned cases.
"""

import json
import re
from pathlib import Path

import pytest

from app.engine.intent import analyze
from app.engine.validation import entities, language_profile, numbers, validate

HOLDOUT = Path(__file__).resolve().parents[3] / "evaluations" / "cases_validation_holdout.json"
CASES = json.loads(HOLDOUT.read_text(encoding="utf-8"))["cases"]


def codes(original: str, optimized: str) -> set[str]:
    return {i.code for i in validate(original, optimized, analyze(original)).hard}


# ── holdout ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_holdout_good_rewrites_pass(case):
    result = validate(case["prompt"], case["good"], analyze(case["prompt"]))
    assert result.passed, [f"{i.code}: {i.detail}" for i in result.hard]


BAD = [(c["id"], c["prompt"], b["text"], b["expect"]) for c in CASES for b in c["bad"]]


@pytest.mark.parametrize(("case_id", "prompt", "bad", "expect"), BAD, ids=[f"{b[0]}-{b[3]}" for b in BAD])
def test_holdout_bad_rewrites_are_caught_with_the_right_code(case_id, prompt, bad, expect):
    assert expect in codes(prompt, bad)


def test_the_holdout_covers_every_language_and_rule():
    assert {c["lang"] for c in CASES} >= {"en", "fr", "ar", "ary"}
    assert {b[3] for b in BAD} >= {
        "entity_missing",
        "number_missing",
        "claim_invented",
        "constraint_changed",
        "currency_missing",
        "unit_missing",
        "constraint_missing",
        "wrong_language",
    }


# ── names ────────────────────────────────────────────────────────────────────


def test_people_companies_and_brands_must_be_kept():
    prompt = "Write a thank-you note from Salma Bennani to the team at Kerzazi Logistics for the Atlas Run event."
    assert {"Salma Bennani", "Kerzazi Logistics", "Atlas Run"} <= set(entities(prompt))
    assert "entity_missing" in codes(prompt, "Write a thank-you note from the founder to the logistics team for the event.")
    assert not codes(prompt, "Write a warm thank-you note from Salma Bennani to Kerzazi Logistics for the Atlas Run event.")


def test_a_city_written_in_the_other_script_counts_as_kept():
    prompt = "Plan a weekend in Fes for two people."
    assert "entity_missing" not in codes(prompt, "خطط لعطلة نهاية أسبوع في فاس لشخصين.") - {"wrong_language"}


def test_a_latin_name_transliterated_into_arabic_script_counts_as_kept():
    # Measured live: Bolt wrote "Lalla Saida f Nador" as "لالة سعيدة ف الناظور" in an Arabic-script answer.
    prompt = "bghit post dyal instagram l boutique dyali Lalla Saida f Nador, tkhfid 25% ghir had l weekend."
    out = "صاوب بوست ديال انستغرام للبوتيك ديالي لالة سعيدة ف الناظور. تخفيض 25% غير هاد الويكاند."
    assert "entity_missing" not in codes(prompt, out)
    assert "entity_missing" in codes(prompt, "صاوب بوست ديال انستغرام للبوتيك ديالي. تخفيض 25% غير هاد الويكاند.")


def test_transliteration_needs_every_word_in_order():
    prompt = "Write a caption for Kerzazi Logistics."
    assert "entity_missing" in codes(prompt, "اكتب تعليقا لشركة كرزازي.")  # only one of the two words


def test_sentence_starts_are_not_mistaken_for_names():
    assert "Please" not in entities("Please write a short bio. Make it friendly.")


# ── numbers, currencies, units ───────────────────────────────────────────────


def test_numbers_are_normalized_and_arabic_digits_read():
    assert numbers("Price 14,500 MAD") == numbers("Price 14 500 MAD") == ["14500"]
    assert "250" in numbers("الثمن ٢٥٠ درهم")


def test_a_dropped_number_or_currency_or_unit_is_hard():
    prompt = "Budget 2500 MAD, delivery within 48 hours, 15% discount."
    assert "number_missing" in codes(prompt, "Budget 2500 MAD, delivery within two days, 15% discount.")
    assert "currency_missing" in codes(prompt, "Budget 2500, delivery within 48 hours, 15% discount.")
    assert "unit_missing" in codes(prompt, "Budget 2500 MAD, delivery within 48, 15 discount.")


def test_invented_facts_are_hard_but_format_suggestions_are_soft():
    prompt = "Write an Instagram caption for my bakery."
    assert "claim_invented" in codes(prompt, "Write an Instagram caption for my bakery, open since 1987, rated 4.9.")
    result = validate(prompt, "Write an Instagram caption for my bakery in under 120 words, with 3 hashtags.")
    assert result.passed and any(i.code == "number_added_format" for i in result.issues)


# ── value tiers: user facts, expert recommendations, unsupported claims ──────


def soft(original: str, optimized: str) -> set[str]:
    return {i.code for i in validate(original, optimized, analyze(original)).issues if i.severity == "soft"}


@pytest.mark.parametrize(
    "optimized",
    [
        "Photograph a ceramic mug on a linen table, shot on an 85mm lens at f/2, soft window light from the left.",
        "Generate a 16:9 video of waves on a cliff at 24 fps, 1080p, slow dolly in.",
        "Animate the logo: scale from 92% to 100% with an ease-out over 300 ms, then hold.",
        "Build the landing page with breakpoints at 768px and 375px, in Python 3.12 for the build script.",
    ],
)
def test_recommendations_for_open_settings_are_allowed_and_reported(optimized):
    prompt = "Make this for my brand: a product photo, a short clip, a logo animation and a landing page."
    assert not codes(prompt, optimized)
    assert "value_suggested" in soft(prompt, optimized)


def test_a_recommendation_that_changes_the_users_value_is_hard():
    prompt = "Crée une vidéo verticale 9:16 de 10 secondes d'un thé à la menthe versé au ralenti."
    changed = "Crée une vidéo verticale 9:16 de 8 secondes d'un thé à la menthe versé au ralenti."
    assert "constraint_changed" in codes(prompt, changed)
    assert "number_missing" not in codes(prompt, changed)  # one problem, reported once
    longer = "Vidéo verticale 9:16 de 10 secondes, prolongée à 15 secondes, d'un thé à la menthe versé au ralenti."
    assert "constraint_changed" in codes(prompt, longer)
    assert "constraint_changed" in codes(prompt, prompt.replace("9:16", "16:9"))


def test_parts_of_the_users_duration_are_not_a_change():
    prompt = "Make a 10-second vertical 9:16 video of mint tea being poured."
    shots = "A 10-second vertical 9:16 video of mint tea being poured: 0-4s close-up of the pour, 4-10s slow pull back."
    assert not codes(prompt, shots)


def test_the_same_value_in_another_unit_counts_as_kept():
    prompt = "Write a voiceover script for a 1 minute product video."
    assert not codes(prompt, "Write a voiceover script for a 60 seconds product video, calm and warm.")


@pytest.mark.parametrize(
    "optimized",
    [
        "Write a post for my bakery. Mention the 20% discount this weekend.",
        "Write a post for my bakery, loved by 5,000 customers.",
        "Write a post for my bakery: croissants from 12 MAD.",
        "Write a post for my bakery, the award-winning bakery of the neighbourhood.",
        "Write a post for my bakery with 15 years of experience.",
    ],
)
def test_unsupported_claims_are_hard(optimized):
    assert "claim_invented" in codes("Write a post for my bakery.", optimized)


def test_a_claim_named_only_to_forbid_it_is_not_a_claim():
    # Measured (run 2, Deep p-fr-copy): the compiler forbade superlatives by quoting them.
    prompt = "Rédige une publicité LinkedIn pour Velo Rif, un service de vélos électriques pour entreprises."
    out = prompt + " Aucun superlatif non prouvé (« le meilleur », « n°1 »). Aucun chiffre ni témoignage inventé."
    assert "claim_invented" not in codes(prompt, out)


def test_numbers_with_no_context_are_soft():
    prompt = "Write a short story about a lighthouse keeper."
    out = "Write a short story about a lighthouse keeper who has kept the light on for 4,336 nights."
    assert not codes(prompt, out)
    assert "number_unverified" in soft(prompt, out)


def test_measured_false_failures_now_pass():
    # Run 2, Deep: p-ar-front failed on the breakpoints 768/375 px, p-fr-script on PowerShell 5.1.
    ar = "برمج صفحة هبوط لمطعم سوشي باستخدام HTML و CSS فقط، متجاوبة مع الهاتف، تحتوي على قائمة طعام وزر للحجز."
    ar_out = ar + " اجعل التصميم مناسبا للشاشات الأقل من 768 بكسل، واختبره على عرض 375 بكسل."
    assert not codes(ar, ar_out)
    fr = "Écris un script PowerShell qui trie les PDF du dossier factures en sous-dossiers par année et par mois."
    assert not codes(fr, fr + " Le script doit fonctionner avec PowerShell 5.1 ou PowerShell 7.")


# ── the result is the instruction itself ─────────────────────────────────────


def test_asking_the_assistant_for_a_prompt_is_hard_unless_the_user_asked_for_one():
    prompt = "Generate a 16:9 image of a lighthouse on a cliff during a storm, oil painting style."
    assert "prompt_about_prompt" in codes(prompt, "Write a detailed image prompt for a lighthouse on a cliff in a storm.")
    assert "prompt_about_prompt" in codes(prompt, prompt + "\nDeliver: image prompt.")
    assert "prompt_about_prompt" not in codes(prompt, prompt + " Create the image itself, not a prompt.")
    asked = "Write a Midjourney prompt for a lighthouse on a cliff during a storm."
    assert "prompt_about_prompt" not in codes(asked, "Write a Midjourney prompt for a lighthouse on a stormy cliff.")


def test_compiler_notes_inside_the_prompt_are_reported():
    # Measured (run 2, Deep p-fr-video).
    prompt = "Crée une vidéo 9:16 de 10 secondes d'un verre de thé à la menthe versé au ralenti."
    out = (
        "Crée une vidéo au format 9:16 d'une durée de 10 secondes montrant un verre de thé à la menthe versé au "
        "ralenti. Fournis la vidéo prête à être utilisée, sans plan, sans étapes et sans questions."
    )
    assert "meta_leakage" in soft(prompt, out)
    assert "meta_leakage" not in soft(prompt, prompt + " Plan serré, lumière chaude en contre-jour.")


def test_headings_on_a_short_content_request_are_reported():
    prompt = "Rédige le texte d'une publicité LinkedIn pour Velo Rif, un service de vélos électriques pour entreprises."
    out = (
        "<objectif>\nRédige une publicité LinkedIn pour Velo Rif.\n</objectif>\n"
        "<contexte>\nVélos électriques pour entreprises.\n</contexte>"
    )
    assert "section_overuse" in soft(prompt, out)
    build = "Build a React dashboard for my sales team with filters and charts."
    assert "section_overuse" not in soft(build, "## Goal\nBuild a React dashboard.\n## Requirements\n- Filters\n- Charts")


def test_no_repair_hint_tells_the_assistant_to_ask_the_user():
    prompt = "Write a post for my bakery in Fes. No emojis. Budget 200 MAD."
    out = "Before you start, ask me questions. Write a post, rated 4.9 by 900 customers, since 1987."
    hard = validate(prompt, out, analyze(prompt)).hard
    assert hard
    for issue in hard:
        assert not re.search(r"\bask (?:the user|me|for)\b|or ask\b", issue.instruction, re.I), issue.instruction


def test_darija_letter_digits_are_not_numbers():
    assert numbers("3afak 3tini chi idea, n2ajjel lmeeting") == []


# ── constraints, language, intent ────────────────────────────────────────────


def test_a_darija_constraint_survives_a_change_of_verb_form():
    # Measured live: "بلا ما نذكر الثمن" became "ما تذكرش الثمن" — the same constraint.
    prompt = "عاوني نكتب رسالة ديال واتساب للكليان ديال Fit Zone بلا ما نذكر الثمن."
    assert "constraint_missing" not in codes(prompt, "رسالة واتساب للكليان ديال Fit Zone، خاصها ما تذكرش الثمن.")
    assert "constraint_missing" in codes(prompt, "رسالة واتساب للكليان ديال Fit Zone.")


def test_an_explicit_negative_constraint_must_survive():
    prompt = "Write a product page for our tea. No emojis, avoid medical claims."
    assert "constraint_missing" in codes(prompt, "Write a product page for our tea with a warm tone.")
    assert "constraint_missing" not in codes(prompt, "Write a product page for our tea. Do not use emojis or medical claims.")


@pytest.mark.parametrize(
    ("text", "primary", "script"),
    [
        ("Write a short email to my landlord about the broken heater.", "en", "latin"),
        ("Rédige un e-mail court à mon propriétaire au sujet du chauffage.", "fr", "latin"),
        ("اكتب رسالة قصيرة إلى المالك بخصوص المدفأة المعطلة.", "ar", "arabic"),
        ("بغيت نكتب رسالة لمول الدار حيت الشوفاج خاسر، عافاك عاوني.", "ary", "arabic"),
        ("bghit nkteb message l mol dar 7it chauffage khasr, 3afak 3awni.", "ary", "latin"),
    ],
)
def test_language_and_script_are_detected(text, primary, script):
    profile = language_profile(text)
    assert (profile.primary, profile.script) == (primary, script)


def test_mixed_french_darija_is_recognised():
    profile = language_profile("Salut, bghit wa7ed email professionnel l client dyali, 3afak, pour demain matin.")
    assert profile.primary == "ary" and profile.mixed_fr_darija
    other = language_profile("wach t9der t3awenni nkteb une lettre de motivation l stage f Casa? merci bzaf")
    assert other.primary == "ary" and other.mixed_fr_darija
    assert not language_profile("bghit nkteb message l mol dar 7it chauffage khasr, 3afak 3awni.").mixed_fr_darija


def test_mixed_darija_may_be_answered_in_french_but_not_in_english():
    prompt = "Salut, bghit wa7ed email professionnel l client dyali, 3afak, pour demain matin."
    assert "wrong_language" not in codes(prompt, "Rédige un e-mail professionnel pour mon client, à envoyer demain matin.")
    assert "wrong_language" in codes(prompt, "Write a professional email to my client for tomorrow morning.")


def test_latin_darija_answered_in_english_is_the_wrong_language():
    prompt = "3afak kteb lia caption l Instagram dyal l7anout dyali f Tanger, bla emojis."
    assert "wrong_language" in codes(prompt, "Write an Instagram caption for my shop in Tangier, no emojis.")


def test_drifting_away_from_the_request_is_a_soft_warning_only():
    prompt = "Summarize this quarterly sales report for the regional managers in five bullet points."
    result = validate(prompt, "Compose an inspiring poem about the ocean at dawn.")
    assert any(i.code == "intent_drift" and i.severity == "soft" for i in result.issues)
