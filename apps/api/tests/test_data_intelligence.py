"""Data intelligence foundation: DAX, Power BI, SQL and ML requests are read as data work, routed to the data
skills, and upgraded without invented tables, columns or measures (local and AI paths alike)."""

import re

import pytest

from app.engine import architect, formats, pipeline, validation
from app.engine.adapters import load_targets
from app.engine.intent import ACTIONS, analyze
from app.engine.local import compile_local
from app.engine.providers import NullProvider
from app.engine.router import route
from app.engine.schemas import OptimizeRequest
from app.engine.tools import CLAIM_BASIS, detect_tools, load_tools
from tests.conftest import FakeProvider
from tests.test_pipeline import compile_payload

DAX = "Write a DAX measure for monthly revenue growth in Power BI"
SQL_MISSING = "Optimize this SQL query"
DATA_SKILLS = {"data.dax-measures", "data.power-bi-modeling", "data.sql"}


def local(prompt: str, registry, mode: str = "quick", platform: str = "chatgpt") -> tuple[str, list[str]]:
    a = analyze(prompt)
    out, _ctx, _imp, questions = compile_local(prompt, a, route(registry, prompt, a, mode), mode, platform, None)
    return out, questions


def domain_skills(registry, prompt: str, mode: str = "quick") -> set[str]:
    return {r.skill.id for r in route(registry, prompt, analyze(prompt), mode) if r.skill.meta.category != "core"}


# ---- the five audit baselines (docs/proposals/2026-11-26-intelligence-layer-architecture.md) ----------------


@pytest.mark.parametrize(
    ("prompt", "modality", "domain", "policy"),
    [
        (DAX, "code", "data", "proceed"),
        (SQL_MISSING, "code", "data", "ask_first"),
        ("Train a model to predict churn without data leakage", "code", "ai", "proceed"),
        ("Build a RAG chatbot over our PDFs", "code", "ai", "proceed"),
        ("Écris une requête SQL qui calcule le panier moyen par mois", "code", "data", "proceed"),
    ],
)
def test_audit_baselines_are_read_as_data_work(prompt, modality, domain, policy):
    a = analyze(prompt)
    assert (a.modality, a.primary_domain, a.execution_policy) == (modality, domain, policy)


def test_calculate_without_a_tool_stays_open():
    # No tool, data or language named: not claimed as DAX or SQL (a known limitation, see TASKS.md).
    a = analyze("Calculate monthly revenue growth")
    assert "data" not in a.domains and a.modality == "text"


# ---- routing: at least 20 cases in en / fr / ar / Darija, with must-not-route -------------------------------


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        (DAX, "data.dax-measures"),
        ("Fix my DAX measure, it returns blank for every month", "data.dax-measures"),
        ("Explain the difference between CALCULATE and FILTER in DAX", "data.dax-measures"),
        ("Write a year over year sales measure in DAX", "data.dax-measures"),
        ("Écris une mesure DAX pour le cumul annuel du chiffre d'affaires", "data.dax-measures"),
        ("Corrige ma mesure DAX qui renvoie des valeurs vides", "data.dax-measures"),
        ("kteb liya DAX measure dyal lmabi3at kol chhar", "data.dax-measures"),
        ("Crée un modèle en étoile pour mon rapport Power BI", "data.power-bi-modeling"),
        ("Should I use bidirectional filtering on my Power BI relationships?", "data.power-bi-modeling"),
        ("Why is my Power BI report slow?", "data.power-bi-modeling"),
        ("Design a star schema for our e-commerce sales data", "data.power-bi-modeling"),
        ("Explique la différence entre une table de faits et une table de dimension", "data.power-bi-modeling"),
        ("Write a SQL query for the top 10 customers by revenue", "data.sql"),
        (SQL_MISSING, "data.sql"),
        ("Écris une requête SQL qui calcule le panier moyen par mois", "data.sql"),
        ("Optimise cette requête SQL lente", "data.sql"),
        ("اكتب استعلام SQL يحسب عدد الطلبات لكل شهر", "data.sql"),
        ("How do window functions work in PostgreSQL?", "data.sql"),
        ("Write a SQLite query that lists orders with no matching customer", "data.sql"),
    ],
)
def test_data_requests_route_their_skill(registry, prompt, expected):
    assert expected in domain_skills(registry, prompt)


@pytest.mark.parametrize(
    "prompt",
    [
        "Write a LinkedIn post about our data team hiring",
        "Design a poster for our SQL meetup",
        "Model photoshoot ideas for a fashion brand",
        "Write a cover letter for a data analyst job",
        "Plan our family relations day at the office",
        "Calculate the tip on a 40 euro dinner",
        "Write a query letter to a literary agent",
        "Write an invitation to join our book club",
        "Write a year in review post for our team",
    ],
)
def test_must_not_route_data_skills(registry, prompt):
    assert not domain_skills(registry, prompt, "professional") & DATA_SKILLS


def test_sql_about_customers_does_not_pull_the_audience_skill(registry):
    skills = domain_skills(registry, "Write a SQL query for the top 10 customers by revenue", "professional")
    assert "data.sql" in skills and "marketing.audience-research" not in skills


# ---- the local engine invents no names ------------------------------------------------------------------------


def test_local_dax_asks_for_code_and_invents_no_names(registry):
    out, _ = local(DAX, registry)
    assert out.startswith(DAX)
    assert "Use only the table, column and measure names I give" in out
    assert "Give the finished DAX measure" in out and "Put the complete code in a code block." in out
    assert "[" not in out  # no Sales[Amount], no [Total Sales]: nothing the user didn't write
    assert not re.search(r"\b(Sales|Revenue|Calendar|Date)\[", out)


def test_a_given_schema_is_used_not_questioned(registry):
    prompt = (
        "In my Power BI model, table Sales has Sales[OrderDate] and Sales[Amount]; the measure [Total Sales] exists. "
        "Write a DAX measure for month-over-month revenue growth as a percentage."
    )
    out, _ = local(prompt, registry, "advanced")
    assert out.startswith(prompt)
    assert "Use only the table" not in out  # the user gave the names: the default is covered
    assert "DIVIDE" in out


def test_time_logic_default_only_for_time_measures(registry):
    monthly, _ = local("Écris une mesure DAX pour le cumul annuel du chiffre d'affaires", registry)
    plain, _ = local("Write a DAX measure for the number of distinct customers", registry, "advanced")
    assert "table de dates" in monthly
    assert "date table" not in plain and "DIVIDE" not in plain


def test_missing_query_is_asked_for_not_invented(registry):
    out, questions = local(SQL_MISSING, registry)
    assert "[paste the query here]" in out and "Don't guess it." in out
    assert questions == ["Paste the query you want worked on."]
    assert "Keep the results exactly the same" in out
    assert "Return the improved code" in out and "SELECT" not in out.upper().replace("SQL", "")


def test_french_output_stays_french(registry):
    out, _ = local("Écris une requête SQL qui calcule le panier moyen par mois", registry)
    assert "N'utilise que les tables et les colonnes que je donne" in out
    assert "Mets le code complet dans un bloc de code." in out and "a code block" not in out


def test_modeling_request_gets_modeling_defaults(registry):
    out, _ = local("Crée un modèle en étoile pour mon rapport Power BI", registry)
    assert "Organise-le en schéma en étoile" not in out  # "modèle en étoile" already says it
    assert "sens unique" in out and "Donne la version finale du modèle de données" in out


def test_explanations_get_no_build_defaults(registry):
    out, _ = local("Explain what a star schema is", registry, "advanced")
    assert out == "Explain what a star schema is."


def test_prompt_ending_in_a_parenthesis_gets_its_full_stop(registry):
    out, _ = local("Write a Python function slugify(text)", registry)
    assert out.startswith("Write a Python function slugify(text). ")


# ---- the AI path carries the same rule ------------------------------------------------------------------------


def test_ai_contract_forbids_made_up_schemas(registry):
    a = analyze(DAX)
    system, user = architect.compile_messages(DAX, a, route(registry, DAX, a, "quick"), "quick", "chatgpt", None, None)
    assert "Data rule:" in system and "never contains a made-up schema" in system
    assert "no table, column or measure names the user didn't give" in system
    assert '"tools_named": ["DAX", "Power BI"]' in user  # in the order the request names them
    poster = analyze("Design a poster for our SQL meetup")
    assert "Data rule:" not in architect.intent_contract(poster, "chatgpt")


async def test_ai_dax_upgrade_with_placeholders_passes_validation(registry):
    upgraded = (
        "Write a DAX measure for monthly revenue growth in Power BI, as a percentage of the previous month. "
        "Use only the table, column and measure names I give; for any you need, use a clearly marked "
        "placeholder and list them after the code. Use DIVIDE so it returns blank when the previous month is "
        "empty, and base it on the model's date table. Put the measure in a code block."
    )
    fake = FakeProvider([compile_payload(upgraded, ["data.dax-measures"])])
    res = (await pipeline.run(OptimizeRequest(prompt=DAX, mode="quick", platform="chatgpt"), registry, fake, 2)).response
    assert res.optimized == upgraded and res.validation.status == "passed", res.validation.issues
    assert "data.dax-measures" in {s.id for s in res.skills}


MOM_WITH_MODEL = (
    "In my Power BI model, table Sales has Sales[OrderDate] and Sales[Amount]; a date table 'Date'[Date] is marked "
    "as a date table and related to Sales[OrderDate]; the measure [Total Sales] = SUM(Sales[Amount]) exists. "
    "Write a DAX measure for month-over-month revenue growth as a percentage."
)


def test_a_measure_in_an_existing_model_gets_no_modeling_defaults(registry):
    # First live A/B run (2026-11-27): the local fallback told the assistant to reshape the model as a star schema.
    out, _ = local(MOM_WITH_MODEL, registry, "advanced")
    assert "star schema" not in out and "single-direction" not in out and "assume" not in out
    assert "Use DIVIDE" in out and "Give the finished DAX measure" in out


def test_code_requests_compile_as_prose_with_code_examples(registry):
    a = analyze("Write a DAX measure for monthly revenue growth in Power BI")
    assert formats.format_policy(a, "chatgpt") == formats.PROSE
    system, _user = architect.compile_messages(
        "Write a DAX measure for monthly revenue growth in Power BI", a, [], "quick", "chatgpt", None, None
    )
    assert "warm, confident tone" not in system and "naming exactly what to hand back" not in system
    post = analyze("Write a LinkedIn post announcing our new bike repair service")
    assert formats.format_policy(post, "chatgpt") == formats.PROSE_DELIVERABLE


def test_compile_notes_copied_into_a_prompt_are_flagged():
    leaked = (
        "Write a DAX measure for monthly revenue growth. The final output must be a short paragraph with the request "
        "detail followed by one sentence naming exactly what to hand back and in what form."
    )
    found = validation.meta_phrases("Write a DAX measure for monthly revenue growth", leaked)
    assert found, "format guidance copied into the prompt must count as meta"


YTD_FR = (
    "Dans mon modèle Power BI : table Sales avec Sales[OrderDate] et Sales[Amount], table de dates 'Date'[Date] "
    "marquée comme table de dates et reliée à Sales[OrderDate], mesure [Total Sales] = SUM(Sales[Amount]). "
    "Écris une mesure DAX du chiffre d'affaires cumulé depuis le début de l'année (YTD)."
)


def test_a_changed_dax_reference_is_a_hard_issue():
    # Second live A/B run (2026-11-27): the upgrade wrote 'Date'[Date] as Date[Date].
    a = analyze(YTD_FR)
    assert validation.code_references(YTD_FR, a) == ["Sales[OrderDate]", "Sales[Amount]", "'Date'[Date]", "[Total Sales]"]
    changed = (
        "Écris la mesure DAX du chiffre d'affaires cumulé (YTD) dans Power BI avec la mesure [Total Sales] = "
        "SUM(Sales[Amount]), la table Sales reliée via Sales[OrderDate] à Date[Date], et place le code dans un bloc de code."
    )
    issues = [i for i in validation.validate(YTD_FR, changed, a).issues if i.code == "entity_missing" and "[" in i.detail]
    assert [i.detail for i in issues] == ["'Date'[Date]"] and issues[0].severity == "hard"
    kept = changed.replace("à Date[Date]", "à 'Date'[Date]")
    assert not [i for i in validation.validate(YTD_FR, kept, a).issues if i.code == "entity_missing"]
    voice = "Voiceover: '[softly] Night falls. You stay.'"  # audio tags are not code references
    assert validation.code_references(voice, analyze(voice)) == []


async def test_a_blank_question_is_replaced_by_the_missing_input(registry):
    payload = compile_payload("Optimize the SQL query below. [paste the SQL query here]", ["data.sql"])
    payload["clarifying_questions"] = [""]  # what the live run returned
    fake = FakeProvider([payload])
    res = (await pipeline.run(OptimizeRequest(prompt=SQL_MISSING, mode="quick", platform="chatgpt"), registry, fake, 2)).response
    assert res.engine_mode == "ai" and res.clarifying_questions == ["Paste the query you want worked on."]


async def test_local_pipeline_labels_itself_local(registry):
    res = (await pipeline.run(OptimizeRequest(prompt=SQL_MISSING, platform="chatgpt"), registry, NullProvider(), 2)).response
    assert res.engine_mode == "local" and res.clarifying_questions == ["Paste the query you want worked on."]


# ---- skill format -------------------------------------------------------------------------------------------


def test_default_actions_and_modalities_are_real(registry):
    modalities = {"text", "code", "image", "video", "motion", "audio"}
    for s in registry:
        for d in s.meta.defaults:
            assert set(d.actions) <= set(ACTIONS), (s.id, d.dimension)
            assert set(d.modalities) <= modalities, (s.id, d.dimension)


# ---- Professional Tool Registry ---------------------------------------------------------------------------


def test_tool_claims_are_sourced_and_dated():
    tools = load_tools()
    assert {"power_bi", "dax", "tmdl", "pbip", "sql", "sqlite", "postgresql", "pandas"} <= set(tools)
    for t in tools.values():
        for group in (t.capabilities, t.integrations, t.constraints):
            for name, f in group.items():
                if f.basis in CLAIM_BASIS:
                    assert f.source.startswith("https://") and re.fullmatch(r"\d{4}-\d{2}-\d{2}", f.checked), (t.id, name)
    assert tools["power_bi"].documented and not tools["sqlite"].documented  # no unchecked claims
    assert "random port" in tools["power_bi"].capabilities["desktop_engine"].claim


def test_tool_registry_is_separate_from_targets():
    assert not set(load_tools()) & set(load_targets())


@pytest.mark.parametrize(
    ("text", "ids"),
    [
        (DAX, ["dax", "power_bi"]),
        ("Using this SQLite schema: orders(id, amount)", ["sqlite"]),
        ("Port this T-SQL procedure to PostgreSQL", ["sql_server", "postgresql"]),
        ("اكتب استعلام SQL", ["sql"]),
        ("Write a LinkedIn post about our data team hiring", []),
        ("Clean this dataframe with pandas", ["pandas"]),
    ],
)
def test_detect_tools(text, ids):
    assert detect_tools(text) == ids
    assert analyze(text).tools == ids
