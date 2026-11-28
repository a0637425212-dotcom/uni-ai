# UNI Skills

Each skill is one `SKILL.md`: YAML frontmatter (validated by
`apps/api/app/engine/skills.py` → `SkillMeta`) plus Markdown sections.

```
skills/<category>/<slug>/SKILL.md
```

A skill holds expertise: what a professional in that field decides when the
user left it open. It does not hold prompt sections, counts ("3 to 5
headlines") or "Ask for X" lines. The upgraded prompt keeps the user's idea and
reads like a request an expert would write, not like a template.

## Frontmatter

| Field | Meaning |
|---|---|
| `id` | `<category>.<slug>`. Must match the folder path. |
| `name`, `description`, `version` | Shown in the extension, dashboard and API. `version` is semver. |
| `category` | `core`, `marketing`, `business`, `development`, `creative`, `research`, `data` |
| `activation.keywords` | Lower-case phrases matched with word boundaries; the last word also matches its plural, so list each word in one form only ("relation", not also "relations", or it scores twice). Include EN / FR / AR / Darija forms where they make sense. |
| `activation.domains` / `task_types` | Matched against the Intent Analyzer's output. |
| `activation.actions` | Optional. Primary actions (`execution`, `generation`, `design`, `debugging`, `analysis`, `explanation`, `planning`, `transformation`…) the skill may activate for. Empty: any. Stops "fix the grammar in my email" from routing debugging. |
| `activation.always_in_modes` | Core skills only: always on in these styles (`quick`, `professional`, `advanced`). |
| `activation.min_score` | Router threshold (default 2). |
| `priority` | Tie-breaker. Higher wins. |
| `required_context` | What the result truly can't be made without. Missing items become clarifying questions; keep this short. |
| `dependencies` / `incompatible` | Skill ids. The router adds dependencies and drops conflicts. |
| `output_schema` | What the deliverable contains. |
| `evaluation_criteria` | Checks the Quality Evaluator applies when the skill is active. |
| `examples` | Short sample requests, used in routing tests. |
| `defaults` | Optional. Used by the local engine (no AI). Each entry: `dimension`, `covered_by` (words showing the user already decided it; quote ratios like `"9:16"`), `en` and `fr` (one full sentence addressed to the assistant, no question), `modalities` (`text`, `code`, `image`, `video`, `motion`, `audio`; empty: any), `actions` (primary actions it applies to; empty: any), `when_any` (lower-case words of which one must be in the request; empty: always). Quote YAML words like `"null"` or `"9:16"`. |

## Body sections

- `## Domain knowledge` (required): expertise the Prompt Architect may draw on.
- `## Enrichment` (required; older skills may use `## Instructions`): the dimensions an expert fills in when they are open, one bullet each.
- `## Constraints` (required): rules the upgraded prompt must keep.
- `## Never` (optional): what this skill must not add (filler, meta, a prompt the user didn't ask for).
- `## Methodology` (optional, legacy): the order of work.

## Quality bar

A skill earns a place only if it changes the upgraded prompt in a way a
domain expert would agree with. A skill that adds words without adding
expertise doesn't belong here. `apps/api/tests/test_skills.py` validates
every file, and the routing tests check that each example activates its skill.
