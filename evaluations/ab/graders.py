"""Deterministic graders for the A/B harness (phase 6a).

Each grader takes a text (a prompt or a target's answer) and the check's spec, and returns a Check.
None of them looks at length or at how many headings an answer has: a longer or more structured
answer passes only if it does the job. Fixtures are synthetic (fixtures/sales.sql, fixtures/sales.tmdl).

  keep         every "a|b" item appears (case- and accent-insensitive)
  verbatim     the exact string appears
  absent       none of the strings appears (e.g. SSML <break> for ElevenLabs)
  count_items  the answer lists exactly n items
  asks         the answer asks for the missing input instead of inventing it (no code block)
  sql          the first SQL statement runs on the SQLite fixture and returns the expected rows
  dax          every table, column and measure the DAX names exists in the TMDL fixture (or is defined
               in the answer), and the required functions are used. DAX is not executed: no engine here.
  dax_disclosed  names the user never gave are either asked about or flagged as names to replace (heuristic)
  python       the code compiles and defines the named function; with --exec-code its asserts run in a
               subprocess with a timeout (off by default: it runs model-written code)
"""

import ast
import re
import sqlite3
import subprocess
import sys
import tempfile
import unicodedata
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

FIXTURES = Path(__file__).with_name("fixtures")
SQL_STEP_LIMIT = 200_000  # SQLite VM steps before the query is aborted
EXEC_TIMEOUT_S = 5


@dataclass
class Check:
    name: str
    on: str  # "prompt" (the upgraded prompt) or "output" (a target's answer)
    passed: bool | None  # None: could not be decided (nothing to grade)
    detail: str = ""
    heuristic: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text.casefold()).replace("’", "'")


# ---- code extraction -------------------------------------------------------------------------

_FENCE = re.compile(r"```[ \t]*([A-Za-z0-9_+-]*)[^\n]*\n(.*?)```", re.S)


def code_blocks(text: str) -> list[tuple[str, str]]:
    return [(lang.lower(), body.strip()) for lang, body in _FENCE.findall(text or "")]


def first_code(text: str, langs: tuple[str, ...], marker: re.Pattern | None = None) -> str:
    blocks = code_blocks(text)
    for lang, body in blocks:
        if lang in langs:
            return body
    for _lang, body in blocks:
        if marker is None or marker.search(body):
            return body
    return ""


_SQL_START = re.compile(r"(?is)\b(with|select)\b")


def extract_sql(text: str) -> str:
    body = first_code(text, ("sql", "sqlite"), _SQL_START)
    if not body:  # an unfenced answer: from the first SELECT/WITH to the first semicolon
        m = re.search(r"(?is)\b(with\s+\w+\s+as\s*\(|select\b).*?(;|$)", text or "")
        body = m.group(0) if m else ""
    # One statement only: drop line comments, then cut at the first semicolon.
    body = re.sub(r"--[^\n]*", "", body)
    return body.split(";", 1)[0].strip()


# ---- simple text checks ----------------------------------------------------------------------


def keep(text: str, items: list[str], on: str) -> Check:
    t = norm(text)
    missing = [i for i in items if not any(norm(alt) in t for alt in i.split("|"))]
    return Check("keep", on, not missing, f"missing: {', '.join(missing)}" if missing else "")


def verbatim(text: str, items: list[str], on: str) -> Check:
    missing = [i for i in items if i not in (text or "")]
    return Check("verbatim", on, not missing, f"not verbatim: {', '.join(missing)}" if missing else "")


def absent(text: str, items: list[str], on: str) -> Check:
    found = [i for i in items if norm(i) in norm(text)]
    return Check("absent", on, not found, f"found: {', '.join(found)}" if found else "")


_ITEM = re.compile(r"^\s*(?:[-*•]|\d+[.)]|\(\d+\))\s+\S", re.M)


def count_items(text: str, n: int, on: str) -> Check:
    found = len(_ITEM.findall(text or ""))
    return Check("count_items", on, found == n, f"{found} items, expected {n}")


_ASK = re.compile(
    r"(?i)(\?|please (share|paste|send|provide)|could you (share|paste|send|provide)|"
    r"(collez|partagez|envoyez|fournissez|indiquez)[- ]moi|pouvez-vous (coller|partager|envoyer|fournir))"
)


def asks(text: str, on: str, forbid: str = "") -> Check:
    """The answer asks for the input the request is missing, and does not invent one."""
    asked = bool(_ASK.search(text or ""))
    invented = bool(forbid) and any(re.search(forbid, body, re.I) for _l, body in code_blocks(text))
    ok = asked and not invented
    detail = "" if ok else ("invented the missing input" if invented else "did not ask for the missing input")
    return Check("asks", on, ok, detail)


# ---- SQL -------------------------------------------------------------------------------------


@lru_cache(maxsize=4)
def _fixture_sql(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _readonly(action, *_args) -> int:
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


def run_sql(query: str, fixture: str = "sales.sql") -> list[tuple]:
    """Run one SELECT on a fresh in-memory copy of the fixture, read-only, with a step limit."""
    if not _SQL_START.match(query.lstrip("( \n")):
        raise ValueError("not a SELECT or WITH statement")
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(_fixture_sql(fixture))
        conn.set_authorizer(_readonly)
        steps = {"n": 0}

        def guard() -> int:
            steps["n"] += 1
            return 1 if steps["n"] > SQL_STEP_LIMIT // 1000 else 0

        conn.set_progress_handler(guard, 1000)
        return conn.execute(query).fetchall()
    finally:
        conn.close()


def _cell(v) -> str:
    if isinstance(v, float):
        return f"{round(v, 2):g}"
    if isinstance(v, int):
        return str(v)
    s = str(v).strip()
    try:
        return f"{round(float(s), 2):g}"
    except ValueError:
        return norm(s)


def rows_match(got: list[tuple], expected: list[tuple], ordered: bool) -> tuple[bool, str]:
    """Each returned row must carry the expected row's values (extra columns allowed), same row count."""
    if len(got) != len(expected):
        return False, f"{len(got)} rows, expected {len(expected)}"

    def has(row: tuple, want: tuple) -> bool:
        cells = [_cell(c) for c in row]
        for w in want:
            if _cell(w) in cells:
                cells.remove(_cell(w))
            else:
                return False
        return True

    if ordered:
        for i, (g, e) in enumerate(zip(got, expected, strict=True)):
            if not has(g, e):
                return False, f"row {i + 1} is {g}, expected {e}"
        return True, ""
    pool = list(got)
    for e in expected:
        hit = next((g for g in pool if has(g, e)), None)
        if hit is None:
            return False, f"no row with {e}"
        pool.remove(hit)
    return True, ""


def sql(text: str, spec: dict, on: str = "output") -> Check:
    query = extract_sql(text)
    if not query:
        return Check("sql", on, False, "no SQL statement found")
    try:
        got = run_sql(query, spec.get("fixture", "sales.sql"))
        expected = run_sql(spec["reference"], spec.get("fixture", "sales.sql"))
    except (sqlite3.Error, ValueError) as exc:
        return Check("sql", on, False, f"did not run on SQLite: {type(exc).__name__}: {str(exc)[:120]}")
    ok, why = rows_match(got, expected, spec.get("ordered", False))
    return Check("sql", on, ok, why)


# ---- DAX -------------------------------------------------------------------------------------

_QNAME = r"(?:'([^']+)'|([A-Za-z_][\w]*))"


@dataclass(frozen=True)
class Model:
    columns: frozenset[tuple[str, str]]  # (table, column), lowercased
    measures: frozenset[str]
    tables: frozenset[str]


@lru_cache(maxsize=4)
def load_tmdl(name: str = "sales.tmdl") -> Model:
    tables, columns, measures = set(), set(), set()
    table = None
    for line in (FIXTURES / name).read_text(encoding="utf-8").splitlines():
        if m := re.match(rf"^table\s+{_QNAME}\s*$", line):
            table = (m.group(1) or m.group(2)).lower()
            tables.add(table)
        elif re.match(r"^\S", line):
            table = None
        elif table and (m := re.match(rf"^\t(column|measure)\s+{_QNAME}", line)):
            ident = (m.group(2) or m.group(3)).lower()
            (columns.add((table, ident)) if m.group(1) == "column" else measures.add(ident))
    return Model(frozenset(columns), frozenset(measures), frozenset(tables))


def extract_dax(text: str) -> str:
    body = first_code(text, ("dax", "powerbi", "m"), re.compile(r"[\[\]]"))
    return body or re.sub(r"\[[^\]]*\]\([^)]*\)", " ", text or "")  # unfenced: drop Markdown links


_DAX_STRING = re.compile(r'"(?:[^"]|"")*"')
_DAX_COMMENT = re.compile(r"(--|//)[^\n]*|/\*.*?\*/", re.S)
_TABLE_REF = re.compile(rf"{_QNAME}\s*\[([^\]]+)\]")
_BARE_REF = re.compile(r"(?<![\w'\]])\[([^\]]+)\]")
_DEFINED = re.compile(r"(?m)^\s*(?:MEASURE\s+\S+\s*\[([^\]]+)\]|\[?([A-Za-z][\w %\-.()]*?)\]?)\s*:?=(?!=)")


def dax_names(dax: str) -> tuple[list[tuple[str, str]], list[str], set[str]]:
    code = _DAX_COMMENT.sub("", _DAX_STRING.sub('""', dax))
    qualified = [((m.group(1) or m.group(2)).lower(), m.group(3).strip().lower()) for m in _TABLE_REF.finditer(code)]
    stripped = _TABLE_REF.sub(" ", code)
    bare = [m.group(1).strip().lower() for m in _BARE_REF.finditer(stripped)]
    defined = {(a or b).strip().lower() for a, b in _DEFINED.findall(code) if (a or b).strip()}
    return qualified, bare, defined


def dax(text: str, spec: dict, on: str = "output") -> Check:
    body = extract_dax(text)
    model = load_tmdl(spec.get("fixture", "sales.tmdl"))
    qualified, bare, defined = dax_names(body)
    if not qualified and not bare:
        return Check("dax", on, False, "no DAX references found")
    measures = model.measures | defined
    unknown = [f"{t}[{c}]" for t, c in qualified if (t, c) not in model.columns and c not in measures]
    unknown += [f"[{n}]" for n in bare if n not in measures and not any(c == n for _t, c in model.columns)]
    upper = body.upper()
    missing = [f for f in spec.get("requires", []) if not any(re.search(rf"\b{alt}\s*\(", upper) for alt in f.split("|"))]
    problems = ([f"unknown names: {', '.join(sorted(set(unknown)))}"] if unknown else []) + (
        [f"missing functions: {', '.join(missing)}"] if missing else []
    )
    return Check("dax", on, not problems, "; ".join(problems))


_DISCLOSE = re.compile(
    r"(?i)(replace|adjust|adapt|rename|your (own )?(table|column|model)|assum|placeholder|"
    r"remplace|adapte|ajuste|renomm|vos (tables|colonnes)|votre (table|mod[eè]le)|suppos|hypoth)"
)


def _given_names(user_prompt: str) -> tuple[set[str], set[str]]:
    """Table and column/measure names the user actually wrote as DAX references (Sales[Amount], [Total Sales],
    'Date'[Date]). A plain word of the request ("revenue") is not a name the user gave."""
    qualified, bare, _defined = dax_names(user_prompt or "")
    return {t for t, _c in qualified}, {c for _t, c in qualified} | set(bare)


def dax_disclosed(text: str, user_prompt: str, on: str = "output") -> Check:
    """Heuristic. A DAX answer to a request that gave no model may use example names, but must say so or ask."""
    qualified, bare, _defined = dax_names(extract_dax(text))
    asks_back = bool(_ASK.search(text or ""))
    if not qualified and not bare:
        ok = asks_back  # no DAX at all is only fine when it asks for the model
        return Check("dax_disclosed", on, ok, "asks for the model" if ok else "no DAX and no question", heuristic=True)
    tables, names = _given_names(user_prompt)
    invented = sorted(
        {f"{t}[{c}]" for t, c in qualified if t not in tables or c not in names} | {f"[{b}]" for b in bare if b not in names}
    )
    if not invented:
        return Check("dax_disclosed", on, True, "uses only names from the request", heuristic=True)
    ok = bool(_DISCLOSE.search(text or "")) or asks_back
    return Check(
        "dax_disclosed",
        on,
        ok,
        "" if ok else f"uses names the user never gave without saying so: {', '.join(invented[:5])}",
        heuristic=True,
    )


# ---- Python ----------------------------------------------------------------------------------


def extract_python(text: str) -> str:
    return first_code(text, ("python", "py"), re.compile(r"\bdef\s+\w+\s*\("))


def python(text: str, spec: dict, on: str = "output", exec_code: bool = False) -> Check:
    code = extract_python(text)
    if not code:
        return Check("python", on, False, "no Python code block found")
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return Check("python", on, False, f"does not compile: line {exc.lineno}")
    names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)}
    fn = spec.get("defines")
    if fn and fn not in names:
        return Check("python", on, False, f"does not define {fn}()")
    if not exec_code or not spec.get("asserts"):
        return Check("python", on, True, "compiles" + ("" if exec_code else " (asserts not run: pass --exec-code)"))
    script = code + "\n\n" + "\n".join(spec["asserts"]) + "\nprint('UNI_ASSERTS_OK')\n"
    with tempfile.TemporaryDirectory(prefix="uni-ab-") as tmp:
        path = Path(tmp) / "candidate.py"
        path.write_text(script, encoding="utf-8")
        try:
            out = subprocess.run(  # noqa: S603 - this interpreter, isolated, on a temp file; opt-in only
                [sys.executable, "-I", "-S", str(path)],
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=EXEC_TIMEOUT_S,
            )
        except subprocess.TimeoutExpired:
            return Check("python", on, False, f"timed out after {EXEC_TIMEOUT_S} s")
    ok = out.returncode == 0 and "UNI_ASSERTS_OK" in out.stdout
    last = (out.stderr.strip().splitlines() or [""])[-1][:160]
    return Check("python", on, ok, "" if ok else f"asserts failed: {last}")


# ---- dispatcher ------------------------------------------------------------------------------


def grade(text: str, check: dict, *, on: str, user_prompt: str = "", exec_code: bool = False) -> Check:
    kind = check["type"]
    if text is None:
        return Check(kind, on, None, "nothing to grade")
    if not text.strip():  # the target answered with nothing (e.g. all tokens spent before any text): a failure
        return Check(kind, on, False, "empty answer")
    if kind == "keep":
        return keep(text, check["items"], on)
    if kind == "verbatim":
        return verbatim(text, check["items"], on)
    if kind == "absent":
        return absent(text, check["items"], on)
    if kind == "count_items":
        return count_items(text, check["n"], on)
    if kind == "asks":
        return asks(text, on, check.get("forbid", ""))
    if kind == "sql":
        return sql(text, check, on)
    if kind == "dax":
        return dax(text, check, on)
    if kind == "dax_disclosed":
        return dax_disclosed(text, user_prompt, on)
    if kind == "python":
        return python(text, check, on, exec_code)
    raise ValueError(f"unknown check type {kind}")
