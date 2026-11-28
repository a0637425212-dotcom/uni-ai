import re
from pathlib import Path

import pytest

from app.engine.intent import analyze
from app.engine.router import route
from app.engine.skills import SkillError, parse_skill


def test_registry_loads_every_skill(registry):
    assert len(registry) >= 15
    categories = {s.meta.category for s in registry}
    assert categories == {"core", "marketing", "business", "development", "creative", "research", "data"}


def test_every_skill_has_actionable_sections(registry):
    for s in registry:
        assert s.bullets(s.guidance_section), f"{s.id} has no enrichment bullets"
        assert s.bullets("Constraints"), f"{s.id} has no constraint bullets"
        assert len(s.sections["Domain knowledge"]) > 200, f"{s.id} domain knowledge is too thin"


@pytest.mark.parametrize("mode", ["professional", "advanced"])
def test_each_example_activates_its_skill(registry, mode):
    failures = []
    for s in registry:
        if s.meta.category == "core" and s.meta.activation.always_in_modes:
            continue
        for ex in s.meta.examples:
            routed = route(registry, ex.input, analyze(ex.input), mode)
            if s.id not in {r.skill.id for r in routed}:
                failures.append(f"{s.id}: {ex.input!r}")
    assert not failures, "examples that don't activate their skill:\n" + "\n".join(failures)


def test_skill_bodies_carry_no_invented_counts_or_ask_lines(registry):
    """Skills hold expertise. A fixed count ("3 to 5 headlines") or an "Ask for X" line ends up in the prompt."""
    for s in registry:
        text = s.guidance + "\n" + s.sections["Constraints"]
        assert not re.search(r"\b\d+\s+(?:to|or)\s+\d+\s+(?:headline|option|step|concept|segment)", text), s.id
        assert not re.search(r"(?m)^- Ask (?:for|the)\b", text), s.id


def test_local_defaults_are_complete_sentences(registry):
    for s in registry:
        for d in s.meta.defaults:
            for text in (d.en, d.fr):
                assert text[0].isupper() and text.rstrip()[-1] in ".!", f"{s.id}/{d.dimension}: {text!r}"
                assert "?" not in text, f"{s.id}/{d.dimension} asks a question"


def _write(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "marketing" / "x-skill" / "SKILL.md"
    p.parent.mkdir(parents=True)
    p.write_text(body, encoding="utf-8")
    return p


VALID_FRONT = """---
id: marketing.x-skill
name: X Skill
category: marketing
version: 1.0.0
description: A test skill with a long enough description.
activation:
  keywords: [xyz]
output_schema: [a]
evaluation_criteria: [b]
examples:
  - input: "xyz please"
---
"""
SECTIONS = "\n".join(f"## {n}\n- something\n" for n in ("Domain knowledge", "Enrichment", "Constraints", "Never"))
OLD_SECTIONS = "\n".join(f"## {n}\n- something\n" for n in ("Domain knowledge", "Methodology", "Instructions", "Constraints"))


def test_parse_valid_skill(tmp_path):
    skill = parse_skill(_write(tmp_path, VALID_FRONT + SECTIONS))
    assert skill.id == "marketing.x-skill"
    assert skill.guidance_section == "Enrichment" and skill.bullets("Never")


def test_old_format_still_parses(tmp_path):
    skill = parse_skill(_write(tmp_path, VALID_FRONT + OLD_SECTIONS))
    assert skill.guidance_section == "Instructions" and skill.bullets(skill.guidance_section)


def test_rejects_missing_enrichment(tmp_path):
    with pytest.raises(SkillError, match="Enrichment"):
        parse_skill(_write(tmp_path, VALID_FRONT + SECTIONS.replace("## Enrichment", "## Notes")))


def test_rejects_missing_section(tmp_path):
    with pytest.raises(SkillError, match="Constraints"):
        parse_skill(_write(tmp_path, VALID_FRONT + SECTIONS.split("## Constraints")[0]))


def test_rejects_id_folder_mismatch(tmp_path):
    with pytest.raises(SkillError, match="does not match folder"):
        parse_skill(_write(tmp_path, VALID_FRONT.replace("marketing.x-skill", "marketing.other") + SECTIONS))


def test_rejects_bad_version(tmp_path):
    with pytest.raises(SkillError):
        parse_skill(_write(tmp_path, VALID_FRONT.replace("1.0.0", "v1") + SECTIONS))
