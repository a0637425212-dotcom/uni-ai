"""Quality Evaluator (spec §29).

Two layers:
  * deterministic guards: always run, in every mode. They catch measurable problems such as
    invented numbers, a dropped user constraint, a language switch, or runaway length.
  * criteria scores: from the model in AI mode, or from heuristics in local mode.

Scores are internal signals for the refinement loop and the UI. They are not a
validated measure of better model outputs (that's what evaluations/ is for), and
every response says so.
"""

import re

from app.engine.intent import Analysis, detect_language
from app.engine.schemas import CriterionScore, Evaluation
from app.engine.validation import meta_phrases

CRITERIA: list[tuple[str, str]] = [
    ("intent_preservation", "Intent preservation"),
    ("result_quality", "Better result"),
    ("expert_enrichment", "Expert enrichment"),
    ("clarity", "Clarity"),
    ("domain_relevance", "Domain relevance"),
    ("instruction_precision", "Instruction precision"),
    ("constraint_compliance", "Constraint compliance"),
    ("model_compatibility", "Model compatibility"),
    ("conciseness", "Conciseness"),
    ("no_meta", "No notes about the prompt"),
    ("unsupported_assumptions", "No invented facts"),
]
LABELS = dict(CRITERIA)

DISCLAIMER_MODEL = (
    "Scored by the AI model against UNI's rubric. An internal quality signal, not a measured improvement in results."
)
DISCLAIMER_HEURISTIC = "Rule-based checks on wording. An internal signal, not a measured improvement in results."

_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_STOP = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "for",
    "my",
    "to",
    "of",
    "in",
    "on",
    "with",
    "le",
    "la",
    "les",
    "de",
    "des",
    "un",
    "une",
    "pour",
    "et",
    "mon",
    "ma",
}


def _content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[\w’'-]{3,}", text.lower()) if w not in _STOP}


def guards(original: str, optimized: str, analysis: Analysis) -> list[str]:
    """Deterministic warnings shown to the user verbatim."""
    warnings: list[str] = []
    new_numbers = sorted(set(_NUM.findall(optimized)) - set(_NUM.findall(original)))
    # Allow small enumerations (e.g. "3 options") the architect legitimately adds.
    suspicious = [n for n in new_numbers if not (n.isdigit() and int(n) <= 10)]
    if suspicious:
        warnings.append(
            "The optimized prompt contains numbers you didn't write ("
            + ", ".join(suspicious[:5])
            + "). Check they match what you want."
        )
    missing_constraints = [c for c in analysis.constraints if c.lower() not in optimized.lower()]
    if missing_constraints:
        warnings.append("Some of your constraints may have been reworded or dropped: " + "; ".join(missing_constraints[:3]))
    src_lang = analysis.language
    out_lang = detect_language(optimized)
    if src_lang in ("en", "fr", "ar") and out_lang in ("en", "fr", "ar") and src_lang != out_lang:
        warnings.append(f"Your prompt looks like {src_lang.upper()} but the result looks like {out_lang.upper()}.")
    if len(optimized) > max(4000, len(original) * 12):
        warnings.append("The optimized prompt is much longer than your original. Consider trimming it.")
    return warnings


def heuristic_evaluation(original: str, optimized: str, analysis: Analysis, skill_count: int) -> Evaluation:
    o_words, n_words = _content_words(original), _content_words(optimized)
    overlap = len(o_words & n_words) / max(1, len(o_words))
    added = len(n_words - o_words)
    kept = sum(c.lower() in optimized.lower() for c in analysis.constraints)
    constraint_score = 10.0 if not analysis.constraints else 10.0 * kept / len(analysis.constraints)
    ratio = len(optimized) / max(1, len(original))
    concise = 9.0 if ratio < 6 else 7.0 if ratio < 12 else 4.0
    new_nums = set(_NUM.findall(optimized)) - set(_NUM.findall(original))
    assumptions = 9.0 if not [n for n in new_nums if not (n.isdigit() and int(n) <= 10)] else 5.0
    enrichment = 8.0 if added >= 8 else 6.0 if added >= 3 else 4.0
    meta = meta_phrases(original, optimized)
    sentences = [x for x in re.split(r"(?<=[.!?])\s+|\n+", optimized) if x.strip()]
    long_sentences = sum(len(x.split()) > 40 for x in sentences)

    raw = {
        "intent_preservation": 10.0 * min(1.0, overlap),
        "result_quality": 7.0 if overlap >= 0.6 and added >= 3 else 5.0,
        "expert_enrichment": enrichment,
        "clarity": 7.0 if not long_sentences else 5.0,
        "domain_relevance": min(9.0, 5.0 + skill_count),
        "instruction_precision": 7.0 if added >= 3 and constraint_score >= 10.0 else 5.0,
        "constraint_compliance": constraint_score,
        "model_compatibility": 7.0,
        "conciseness": concise,
        "no_meta": 4.0 if meta else 9.0,
        "unsupported_assumptions": assumptions,
    }
    explain = {
        "intent_preservation": f"{round(overlap * 100)}% of your key words carried over.",
        "result_quality": "Rule-based estimate from what was kept and added.",
        "expert_enrichment": f"{added} new descriptive word(s) added to your request.",
        "clarity": "Sentences are a readable length." if not long_sentences else "Some sentences are very long.",
        "domain_relevance": f"{skill_count} skill(s) contributed guidance.",
        "instruction_precision": "Adds detail and keeps your constraints."
        if raw["instruction_precision"] > 6
        else "Little detail added, or a constraint was reworded.",
        "constraint_compliance": f"{kept}/{len(analysis.constraints)} stated constraints kept verbatim."
        if analysis.constraints
        else "No explicit constraints to preserve.",
        "model_compatibility": "Uses formatting the target platform renders.",
        "conciseness": f"{ratio:.1f}× the original length.",
        "no_meta": "Contains notes about how the prompt was written." if meta else "Only the instruction itself.",
        "unsupported_assumptions": "No new figures introduced." if assumptions > 8 else "New figures introduced.",
    }
    criteria = [CriterionScore(key=k, label=LABELS[k], score=round(raw[k], 1), explanation=explain[k]) for k, _ in CRITERIA]
    return Evaluation(
        overall=round(sum(c.score for c in criteria) / len(criteria), 1),
        criteria=criteria,
        method="heuristic",
        disclaimer=DISCLAIMER_HEURISTIC,
    )


def model_evaluation(
    scores: list[dict],
) -> Evaluation:
    by_key = {s["key"]: s for s in scores if s.get("key") in LABELS}
    criteria = []
    for key, label in CRITERIA:
        s = by_key.get(key)
        if s is None:
            continue
        criteria.append(
            CriterionScore(
                key=key,
                label=label,
                score=max(0.0, min(10.0, float(s["score"]))),
                explanation=str(s.get("explanation", ""))[:400],
            )
        )
    if not criteria:
        raise ValueError("evaluator returned no usable criteria")
    return Evaluation(
        overall=round(sum(c.score for c in criteria) / len(criteria), 1),
        criteria=criteria,
        method="model",
        disclaimer=DISCLAIMER_MODEL,
    )
