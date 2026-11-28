"""Skill Router (spec §26): deterministic scoring + dependency/conflict resolution.

Scoring for a domain skill:
  +2 per distinct activation keyword found (capped at 6)
  +1 if the analyzed domain matches one of the skill's domains
  +1 if the analyzed task type matches
  +3 if the request is for media (image, video, motion, audio) and the skill's defaults are for that medium
A skill activates only when it has at least one keyword hit AND reaches min_score.
Domain/task matches alone never activate anything, which keeps unrelated skills
(and their tokens) out of the prompt.
"""

from dataclasses import dataclass

from app.engine.intent import Analysis, contains, normalize
from app.engine.skills import Skill, SkillRegistry

MAX_DOMAIN_SKILLS = {"quick": 2, "professional": 5, "advanced": 6}
MEDIA = ("image", "video", "motion", "audio")
MEDIA_BONUS = 3


@dataclass(frozen=True)
class RoutedSkill:
    skill: Skill
    score: float
    reason: str


def _score(skill: Skill, text_norm: str, analysis: Analysis) -> tuple[float, list[str], list[str]]:
    hits = [k for k in skill.meta.activation.keywords if contains(text_norm, k)]
    score = min(len(hits) * 2, 6)
    why: list[str] = []
    if analysis.primary_domain in skill.meta.activation.domains or set(analysis.domains) & set(skill.meta.activation.domains):
        score += 1
        why.append("domain")
    if analysis.task_type in skill.meta.activation.task_types:
        score += 1
        why.append("task")
    # A request for media (a voiceover, a clip) needs the skill made for that medium more than the copy or ad
    # skills its other words trigger. The medium comes from the skill's own defaults.
    if hits and analysis.modality in MEDIA and not analysis.wants_prompt:
        if analysis.modality in {m for d in skill.meta.defaults for m in d.modalities}:
            score += MEDIA_BONUS
            why.append(analysis.modality)
    return float(score), hits, why


def route(
    registry: SkillRegistry,
    prompt: str,
    analysis: Analysis,
    mode: str,
    pinned: list[str] | None = None,
    disabled: list[str] | None = None,
) -> list[RoutedSkill]:
    text = normalize(prompt)
    disabled_set = set(disabled or [])
    chosen: dict[str, RoutedSkill] = {}

    # 1. Core skills that are always on for this mode.
    for s in registry:
        if mode in s.meta.activation.always_in_modes and s.id not in disabled_set:
            chosen[s.id] = RoutedSkill(s, 10.0 + s.meta.priority / 100, "Core skill, always on")

    # 2. Scored domain skills (and keyword-triggered core skills).
    candidates: list[RoutedSkill] = []
    for s in registry:
        if s.id in chosen or s.id in disabled_set:
            continue
        score, hits, why = _score(s, text, analysis)
        if s.meta.activation.actions and analysis.action not in s.meta.activation.actions:
            continue
        if hits and score >= s.meta.activation.min_score:
            detail = f"Matched “{', '.join(hits[:3])}”" + (f" · {' + '.join(why)} match" if why else "")
            candidates.append(RoutedSkill(s, score + s.meta.priority / 1000, detail))
    candidates.sort(key=lambda r: -r.score)

    limit = MAX_DOMAIN_SKILLS.get(mode, 4)
    domain_count = 0
    for c in candidates:
        is_core = c.skill.meta.category == "core"
        if not is_core and domain_count >= limit:
            continue
        chosen[c.skill.id] = c
        domain_count += 0 if is_core else 1

    # 3. User-pinned skills always win (if they exist and aren't disabled).
    for sid in pinned or []:
        s = registry.get(sid)
        if s and sid not in disabled_set:
            chosen[sid] = RoutedSkill(s, 20.0, "Pinned in your skill preferences")

    # 4. Dependencies of selected domain skills.
    for r in list(chosen.values()):
        for dep in r.skill.meta.dependencies:
            s = registry.get(dep)
            if s and dep not in chosen and dep not in disabled_set:
                chosen[dep] = RoutedSkill(s, r.score - 0.5, f"Required by {r.skill.meta.name}")

    # 5. Conflicts: keep the higher-scoring side.
    for r in sorted(chosen.values(), key=lambda x: -x.score):
        if r.skill.id not in chosen:
            continue
        for bad in r.skill.meta.incompatible:
            if bad in chosen and chosen[bad].score <= r.score:
                del chosen[bad]

    return sorted(chosen.values(), key=lambda r: (r.skill.meta.category != "core", -r.score))
