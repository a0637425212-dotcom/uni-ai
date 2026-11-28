"""Skill registry: loads and validates skills/<category>/<slug>/SKILL.md."""

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Category = Literal["core", "marketing", "business", "development", "creative", "research", "data"]
# Prompt styles skills activate in (the engine maps Quick to quick, Deep to advanced).
Mode = Literal["quick", "professional", "advanced"]
REQUIRED_SECTIONS = ("Domain knowledge", "Constraints")
# The expertise a skill adds: "Enrichment" (what an expert decides when the user left it open). Older skills
# still use "Instructions"; one of the two is required. "Never" (what the skill must not add) is optional.
GUIDANCE_SECTIONS = ("Enrichment", "Instructions")
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
_ID = re.compile(r"^[a-z]+\.[a-z0-9]+(?:-[a-z0-9]+)*$")


class Activation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    keywords: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    task_types: list[str] = Field(default_factory=list)
    # Primary actions (intent.ACTIONS) the skill may activate for. Empty: any. Stops "fix the grammar in my
    # email" from routing debugging just because it says "fix".
    actions: list[str] = Field(default_factory=list)
    always_in_modes: list[Mode] = Field(default_factory=list)
    min_score: float = 2

    @field_validator("keywords")
    @classmethod
    def _normalize(cls, v: list[str]) -> list[str]:
        seen: dict[str, None] = {}
        for k in v:
            k = str(k).strip().lower()
            if k:
                seen.setdefault(k, None)
        return list(seen)


class Example(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input: str
    note: str | None = None


class Default(BaseModel):
    """One dimension an expert fills in when the user left it open, for the deterministic local engine.
    `covered_by`: words showing the user already decided it. `en`/`fr`: one full sentence, addressed to the
    assistant, that adds the expert choice. `modalities`: only for these (empty: any). `actions`: only for these
    primary actions (empty: any). `when_any`: only when the request has one of these words (empty: always), so
    a time-intelligence default stays out of a measure that has nothing to do with time."""

    model_config = ConfigDict(extra="forbid")
    dimension: str
    covered_by: list[str] = Field(default_factory=list)
    en: str = Field(min_length=10)
    fr: str = Field(min_length=10)
    modalities: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    when_any: list[str] = Field(default_factory=list)

    @field_validator("covered_by", mode="before")
    @classmethod
    def _strings_only(cls, v: list) -> list:
        # YAML 1.1 reads an unquoted 9:16 as the number 556: quote ratios in SKILL.md.
        bad = [x for x in v or [] if not isinstance(x, str)]
        if bad:
            raise ValueError(f'covered_by entries must be quoted strings (got {bad!r}); quote ratios like "9:16"')
        return v

    @field_validator("covered_by", "when_any")
    @classmethod
    def _lower(cls, v: list[str]) -> list[str]:
        return [str(k).strip().lower() for k in v if str(k).strip()]


class SkillMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str = Field(min_length=2, max_length=60)
    category: Category
    version: str
    description: str = Field(min_length=10, max_length=240)
    priority: int = Field(default=50, ge=0, le=100)
    activation: Activation
    required_context: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    incompatible: list[str] = Field(default_factory=list)
    output_schema: list[str] = Field(min_length=1)
    evaluation_criteria: list[str] = Field(min_length=1)
    examples: list[Example] = Field(min_length=1)
    defaults: list[Default] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def _id_format(cls, v: str) -> str:
        if not _ID.match(v):
            raise ValueError(f"invalid skill id {v!r}; expected <category>.<kebab-slug>")
        return v

    @field_validator("version")
    @classmethod
    def _semver(cls, v: str) -> str:
        if not _SEMVER.match(str(v)):
            raise ValueError("version must be semver X.Y.Z")
        return str(v)

    @model_validator(mode="after")
    def _consistency(self) -> "SkillMeta":
        if not self.id.startswith(f"{self.category}."):
            raise ValueError("id prefix must equal category")
        if self.category == "core" and not self.activation.always_in_modes and not self.activation.keywords:
            raise ValueError("core skill needs always_in_modes or keywords")
        if self.category != "core" and not self.activation.keywords:
            raise ValueError("domain skills need activation keywords")
        if self.id in self.dependencies or self.id in self.incompatible:
            raise ValueError("skill cannot depend on / conflict with itself")
        return self


@dataclass(frozen=True)
class Skill:
    meta: SkillMeta
    sections: dict[str, str]
    path: Path

    @property
    def id(self) -> str:
        return self.meta.id

    @property
    def guidance_section(self) -> str:
        return next((n for n in GUIDANCE_SECTIONS if self.sections.get(n)), GUIDANCE_SECTIONS[0])

    @property
    def guidance(self) -> str:
        return self.sections.get(self.guidance_section, "")

    def bullets(self, section: str) -> list[str]:
        return [line.strip()[2:].strip() for line in self.sections.get(section, "").splitlines() if line.strip().startswith("- ")]


class SkillError(ValueError):
    pass


def parse_skill(path: Path) -> Skill:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise SkillError(f"{path}: missing YAML frontmatter")
    try:
        _, front, body = text.split("---", 2)
        data = yaml.safe_load(front)
    except (ValueError, yaml.YAMLError) as exc:
        raise SkillError(f"{path}: unreadable frontmatter: {exc}") from exc
    try:
        meta = SkillMeta.model_validate(data)
    except Exception as exc:
        raise SkillError(f"{path}: {exc}") from exc

    expected_id = f"{path.parent.parent.name}.{path.parent.name}"
    if meta.id != expected_id:
        raise SkillError(f"{path}: id {meta.id!r} does not match folder ({expected_id!r})")

    sections: dict[str, str] = {}
    current: str | None = None
    for line in body.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = ""
        elif current is not None:
            sections[current] += line + "\n"
    for name in REQUIRED_SECTIONS:
        if not sections.get(name, "").strip():
            raise SkillError(f"{path}: missing or empty section '## {name}'")
    if not any(sections.get(n, "").strip() for n in GUIDANCE_SECTIONS):
        raise SkillError(f"{path}: missing or empty section '## Enrichment'")
    return Skill(meta=meta, sections={k: v.strip() for k, v in sections.items()}, path=path)


class SkillRegistry:
    def __init__(self, skills: list[Skill]):
        self._by_id = {s.id: s for s in skills}
        if len(self._by_id) != len(skills):
            raise SkillError("duplicate skill ids")
        for s in skills:
            for ref in (*s.meta.dependencies, *s.meta.incompatible):
                if ref not in self._by_id:
                    raise SkillError(f"{s.id}: references unknown skill {ref!r}")

    def __iter__(self):
        return iter(self._by_id.values())

    def __len__(self) -> int:
        return len(self._by_id)

    def get(self, skill_id: str) -> Skill | None:
        return self._by_id.get(skill_id)


def load_registry(root: Path) -> SkillRegistry:
    files = sorted(root.glob("*/*/SKILL.md"))
    if not files:
        raise SkillError(f"no skills found under {root}")
    return SkillRegistry([parse_skill(p) for p in files])


@lru_cache
def get_registry(root: str) -> SkillRegistry:
    return load_registry(Path(root))
