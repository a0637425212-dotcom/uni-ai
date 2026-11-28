"""UNI Engine API contract (Python side). Mirrors packages/shared/src/engine.ts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Assistants, then media tools (phase 4; capabilities from targets.json). Midjourney, Veo and Seedance wait
# until their docs are verified (phase 0 report).
PlatformId = Literal[
    "chatgpt",
    "claude",
    "gemini",
    "grok",
    "perplexity",
    "deepseek",
    "mistral",
    "generic",
    "nano_banana",
    "kling",
    "higgsfield",
    "elevenlabs",
]
# quick: one interactive model call + deterministic validation (+1 repair call on failure).
# deep: a stronger model, validation, and a quality check by a different model; takes longer.
# auto: deep for high-complexity prompts, quick otherwise.
# "professional" and "advanced" are accepted from older clients: they mean auto and deep.
Mode = Literal["quick", "deep", "auto", "professional", "advanced"]
ResolvedMode = Literal["quick", "deep"]
ValidationStatus = Literal["passed", "repaired", "failed", "skipped"]
ImprovementCategory = Literal["clarity", "context", "constraints", "deliverable", "structure", "model-fit"]
MAX_PROMPT_CHARS = 20_000


class OptimizeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    prompt: str = Field(min_length=1, max_length=MAX_PROMPT_CHARS)
    platform: PlatformId = "generic"
    mode: Mode = "auto"
    target_model: str | None = Field(default=None, max_length=120)
    language: str | None = Field(default=None, max_length=16)
    custom_instructions: str | None = Field(default=None, max_length=4_000)
    pinned_skills: list[str] = Field(default_factory=list, max_length=12)
    disabled_skills: list[str] = Field(default_factory=list, max_length=64)
    save_to_history: bool = False

    @field_validator("pinned_skills", "disabled_skills")
    @classmethod
    def _short_ids(cls, v: list[str]) -> list[str]:
        if any(len(s) > 80 for s in v):
            raise ValueError("skill ids are at most 80 characters")
        return v


class Intent(BaseModel):
    primary_objective: str
    secondary_objectives: list[str] = Field(default_factory=list)
    domain: str
    task_type: str
    complexity: Literal["low", "medium", "high"]
    expected_deliverable: str
    constraints: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    target_model: str | None = None
    language: str


class ContextReport(BaseModel):
    facts: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    preferences: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)


class ActivatedSkill(BaseModel):
    id: str
    name: str
    category: str
    score: float
    reason: str


class CriterionScore(BaseModel):
    key: str
    label: str
    score: float = Field(ge=0, le=10)
    explanation: str


class Evaluation(BaseModel):
    overall: float = Field(ge=0, le=10)
    criteria: list[CriterionScore]
    method: Literal["model", "heuristic"]
    disclaimer: str


class Improvement(BaseModel):
    category: ImprovementCategory
    description: str


class ValidationIssue(BaseModel):
    code: str  # entity_missing, number_missing, constraint_changed, claim_invented, value_suggested, ...
    severity: Literal["hard", "soft"]  # hard issues trigger a repair; soft ones are shown only
    message: str


class ValidationReport(BaseModel):
    """Deterministic checks on the AI result: names, numbers, currencies, units, constraints, language."""

    status: ValidationStatus  # passed | repaired (failed, then fixed) | failed (still has hard issues) | skipped (local engine)
    issues: list[ValidationIssue] = Field(default_factory=list)  # what remains on the returned prompt
    repair_attempted: bool = False
    fixed: list[str] = Field(default_factory=list)  # codes of hard issues the repair call fixed
    checked: list[str] = Field(default_factory=list)  # the checks that ran


class Usage(BaseModel):
    input_tokens: int
    output_tokens: int
    calls: int = 0  # model calls made for this optimization
    provider_ms: int = 0  # time spent waiting on the provider (part of latency_ms)


class OptimizeResponse(BaseModel):
    id: str
    engine_mode: Literal["ai", "local"]
    mode: Mode = "auto"  # what the client asked for
    resolved_mode: ResolvedMode = "quick"  # what ran
    original: str
    optimized: str
    intent: Intent
    context: ContextReport
    skills: list[ActivatedSkill]
    evaluation: Evaluation
    improvements: list[Improvement]
    clarifying_questions: list[str]
    refinement_rounds: int
    warnings: list[str]
    provider: str | None = None  # which provider answered (nvidia, anthropic); None for the local engine
    model: str | None
    evaluator_model: str | None = None  # Deep: the model that scored the prompt (a different one when possible)
    validation: ValidationReport | None = None
    usage: Usage | None
    latency_ms: int
    saved: bool


class SkillSummary(BaseModel):
    id: str
    name: str
    category: str
    description: str
    version: str
