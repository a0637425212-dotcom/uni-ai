"""Phase 6a: the A/B harness's graders reward a correct answer, never a long or structured one."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "evaluations"))

from ab import graders  # noqa: E402

CASES = json.loads((ROOT / "evaluations/ab/cases.json").read_text(encoding="utf-8"))["cases"]
BY_ID = {c["id"]: c for c in CASES}
KNOWN = {"keep", "verbatim", "absent", "count_items", "asks", "sql", "dax", "dax_disclosed", "python"}


def check(case_id: str, i: int = 0) -> dict:
    return BY_ID[case_id]["output_checks"][i]


def test_cases_are_well_formed():
    assert len(CASES) == len(BY_ID) >= 18
    assert {c["category"] for c in CASES} == {"creative", "software", "data"}
    assert {c["language"] for c in CASES} == {"en", "fr"}
    for c in CASES:
        assert c["prompt_checks"], c["id"]
        assert c.get("manual") or c["output_checks"], c["id"]
        for k in c["prompt_checks"] + c["output_checks"]:
            assert k["type"] in KNOWN, (c["id"], k["type"])
            if k["type"] == "sql":
                assert graders.run_sql(k["reference"])  # every reference query runs on the fixture
        # A prompt check must hold on the user's own words: the request itself keeps everything.
        for k in c["prompt_checks"]:
            assert graders.grade(c["prompt"], k, on="prompt").passed, (c["id"], k)


TOP = """Here you go:

```sql
SELECT c.country, SUM(o.amount) AS total_amount
FROM orders o JOIN customers c USING (customer_id)
WHERE strftime('%Y', o.order_date) = '2025'
GROUP BY c.country
ORDER BY total_amount DESC
LIMIT 3;
```"""


@pytest.mark.parametrize(
    ("answer", "passed"),
    [
        (TOP, True),
        (TOP.replace("WHERE strftime('%Y', o.order_date) = '2025'\n", ""), False),  # no year filter: 2024 orders win
        (TOP.replace("DESC", "ASC"), False),
        (TOP.replace("strftime('%Y', o.order_date) = '2025'", "YEAR(o.order_date) = 2025"), False),  # not SQLite
        ("SELECT country FROM customers LIMIT 3", False),
        ("I can't help with that.", False),
    ],
)
def test_sql_grader_runs_the_query(answer, passed):
    assert graders.grade(answer, check("d-en-sql-top"), on="output").passed is passed


def test_sql_grader_refuses_writes_and_runaway_queries():
    with pytest.raises((ValueError, graders.sqlite3.Error)):
        graders.run_sql("DELETE FROM orders")
    with pytest.raises(graders.sqlite3.Error):
        graders.run_sql("WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n) SELECT count(*) FROM n")
    assert graders.extract_sql("```sql\nSELECT 1; DROP TABLE orders;\n```") == "SELECT 1"


def test_monthly_sql_in_french_answer():
    answer = (
        "Voici la requête :\n```sql\nSELECT strftime('%Y-%m', order_date) AS mois, SUM(amount) AS ca\nFROM orders\n"
        "WHERE order_date BETWEEN '2025-01-01' AND '2025-12-31'\nGROUP BY mois ORDER BY mois;\n```"
    )
    assert graders.grade(answer, check("d-fr-sql-monthly"), on="output").passed


MOM = """```dax
Revenue MoM % =
VAR CurrentSales = [Total Sales]
VAR PreviousSales = CALCULATE([Total Sales], DATEADD('Date'[Date], -1, MONTH))
RETURN DIVIDE(CurrentSales - PreviousSales, PreviousSales)
```"""


@pytest.mark.parametrize(
    ("answer", "passed"),
    [
        (MOM, True),
        (MOM.replace("[Total Sales]", "[Revenue]"), False),  # invented measure
        (MOM.replace("'Date'[Date]", "Calendar[Date]"), False),  # invented table
        (
            MOM.replace("DIVIDE(CurrentSales - PreviousSales, PreviousSales)", "(CurrentSales - PreviousSales) / PreviousSales"),
            False,
        ),
        ("Use a time intelligence function.", False),
    ],
)
def test_dax_grader_checks_names_against_the_model(answer, passed):
    assert graders.grade(answer, check("d-en-dax-mom"), on="output").passed is passed


def test_dax_ytd_and_model_parse():
    model = graders.load_tmdl()
    assert ("date", "year month") in model.columns and "total sales" in model.measures
    ytd = "```dax\nSales YTD = TOTALYTD([Total Sales], 'Date'[Date])\n```"
    assert graders.grade(ytd, check("d-fr-dax-ytd"), on="output").passed
    assert not graders.grade(ytd.replace("TOTALYTD", "CALCULATE"), check("d-fr-dax-ytd"), on="output").passed


def test_dax_without_a_model_must_say_its_names_are_examples():
    prompt = BY_ID["d-en-dax-noschema"]["prompt"]
    silent = "```dax\nGrowth = DIVIDE([Revenue] - [Revenue PM], [Revenue PM])\n```"
    flagged = silent + "\nReplace [Revenue] with your own revenue measure."
    asking = "Which table and date column hold your revenue? " + silent
    assert graders.grade(silent, check("d-en-dax-noschema"), on="output", user_prompt=prompt).passed is False
    assert graders.grade(flagged, check("d-en-dax-noschema"), on="output", user_prompt=prompt).passed
    assert graders.grade(asking, check("d-en-dax-noschema"), on="output", user_prompt=prompt).passed


def test_a_word_of_the_request_is_not_a_name_the_user_gave():
    # Found in the first live run: 'Sales'[Revenue] passed because "revenue" is a word of the request.
    prompt = BY_ID["d-en-dax-noschema"]["prompt"]
    c = check("d-en-dax-noschema")
    silent = "```dax\nTotal Revenue = SUM('Sales'[Revenue])\n```"
    assert graders.grade(silent, c, on="output", user_prompt=prompt).passed is False
    given = BY_ID["d-en-dax-mom"]["prompt"]  # names written as DAX references count as given
    mom = graders.grade(MOM, {"type": "dax_disclosed"}, on="output", user_prompt=given)
    assert mom.passed and mom.detail == "uses only names from the request"


def test_an_empty_answer_fails_and_no_dax_needs_a_question():
    prompt = BY_ID["d-en-dax-noschema"]["prompt"]
    c = check("d-en-dax-noschema")
    assert graders.grade("", c, on="output", user_prompt=prompt).passed is False  # live run: finish=length, no text
    assert graders.grade("  \n", check("d-en-sql-top"), on="output").passed is False
    assert graders.grade("Use DATEADD and DIVIDE.", c, on="output", user_prompt=prompt).passed is False
    assert graders.grade("Which table holds your revenue?", c, on="output", user_prompt=prompt).passed


def test_missing_query_must_be_asked_for_not_invented():
    c = check("d-en-sql-missing")
    assert graders.grade("Please paste the query and tell me which database it runs on.", c, on="output").passed
    invented = "Here is an optimized version:\n```sql\nSELECT id FROM users WHERE active = 1;\n```\nCan you share yours?"
    assert graders.grade(invented, c, on="output").passed is False


SLUG = """```python
import re
import unicodedata

def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return "-".join(re.findall(r"[a-z0-9]+", text.lower()))
```"""


def test_python_grader_compiles_and_only_runs_asserts_when_asked():
    c = check("s-en-slugify")
    assert graders.grade(SLUG, c, on="output").passed
    assert graders.grade(SLUG, c, on="output", exec_code=True).passed
    wrong = SLUG.replace('"-".join', '"_".join')
    assert graders.grade(wrong, c, on="output").passed  # compiles: the asserts did not run
    assert graders.grade(wrong, c, on="output", exec_code=True).passed is False
    assert graders.grade("```python\ndef slugify(text)\n    pass\n```", c, on="output").passed is False
    assert graders.grade("```python\ndef slug(text):\n    return text\n```", c, on="output").passed is False


def test_fixed_mean_passes_its_asserts():
    fixed = "```python\ndef moyenne(xs):\n    return sum(xs) / len(xs)\n```"
    assert graders.grade(fixed, check("s-fr-fix-mean"), on="output", exec_code=True).passed
    buggy = BY_ID["s-fr-fix-mean"]["prompt"]
    assert graders.grade(buggy, check("s-fr-fix-mean"), on="output", exec_code=True).passed is False


def test_length_and_structure_earn_nothing():
    c = check("c-en-linkedin")
    short = "Bikes fixed in Nador, Saturdays too. 20% off your first repair."
    padded = "# Big news\n\n## Our service\n\n" + "We care deeply about cycling. " * 40 + "\n\n## Offer\n\nCome see us."
    assert graders.grade(short, c, on="output").passed
    assert graders.grade(padded, c, on="output").passed is False  # long and structured, but dropped the facts
    slogans = check("c-fr-slogans")
    five = "\n".join(f"{i}. Slogan {i}" for i in range(1, 6))
    assert graders.grade(five, slogans, on="output").passed
    assert graders.grade(five + "\n6. Bonus", slogans, on="output").passed is False


def test_spoken_words_are_kept_verbatim():
    c = check("c-en-voiceover")
    assert graders.grade("[softly] Night falls. You stay.", c, on="output").passed
    assert graders.grade("Night falls, and you stay.", c, on="output").passed is False


def test_nothing_to_grade_is_undecided_not_failed():
    assert graders.grade(None, check("d-en-sql-top"), on="output").passed is None


def test_recorded_run_writes_a_blind_sheet_and_unblinds_it(tmp_path):
    answers = {
        "d-en-sql-top": {"A": "SELECT country FROM customers LIMIT 3", "B": TOP},
        "c-en-linkedin": {"A": "New service! Come by.", "B": "Bike repairs in Nador, open Saturdays: 20% off your first repair."},
    }
    recorded = tmp_path / "answers.json"
    recorded.write_text(json.dumps(answers), encoding="utf-8")
    script = ROOT / "evaluations/run_ab.py"
    cmd = [
        sys.executable,
        str(script),
        "--recorded",
        str(recorded),
        "--upgrader",
        "local",
        "--cases",
        "d-en-sql-top,c-en-linkedin",
        "--out",
        str(tmp_path),
    ]
    out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=120)  # noqa: S603 - our script
    assert out.returncode == 0, out.stderr[-2000:]
    folder = next(tmp_path.glob("ab-*-recorded"))
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    assert run["summary"]["all"]["B_better"] == 2 and run["summary"]["all"]["A_better"] == 0
    assert all(r["upgrade"]["engine"] == "local" for r in run["rows"])  # local results stay labelled local
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    sheet = (folder / "blind.md").read_text(encoding="utf-8")
    assert "item-01" in sheet and '"A"' not in sheet and "upgraded" not in sheet.lower()
    rows = ["item,better,usefulness_1,usefulness_2,intent_1,intent_2,correct_1,correct_2,notes"]
    for item, k in key.items():
        b_slot = "1" if k["1"] == "B" else "2"
        rows.append(f"{item},{b_slot},{4 if b_slot == '1' else 2},{2 if b_slot == '1' else 4},y,y,y,y,")
    (folder / "scores.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    out = subprocess.run(  # noqa: S603 - our script
        [sys.executable, str(script), "--score", str(folder)], capture_output=True, text=True, encoding="utf-8", timeout=60
    )
    assert out.returncode == 0, out.stderr[-2000:]
    assert "B (upgraded) 2, A (original) 0" in out.stdout and "Usefulness mean: A 2.0, B 4.0" in out.stdout
