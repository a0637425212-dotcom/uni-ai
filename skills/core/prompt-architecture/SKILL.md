---
id: core.prompt-architecture
name: Prompt Architecture
category: core
version: 2.0.0
description: Shapes the upgraded prompt to fit the request, as prose or with sections only where they earn a place.
priority: 95
activation:
  always_in_modes: [professional, advanced]
  keywords: []
required_context: []
dependencies: [core.intent-analysis]
incompatible: []
output_schema: [optimized_prompt]
evaluation_criteria:
  - The format fits the request, with prose for media and short copy and sections only for multi-part work.
  - Every sentence changes the result.
examples:
  - input: "summarize this article"
---

## Domain knowledge
The shape of a prompt follows the request, not a template. An image, a video,
an animation, a voiceover or a short piece of copy reads best as one direct
instruction in plain sentences, with expert choices folded into the sentences
they qualify ("a 16:9 oil painting lit by a single warm beam"). Content such as
an ad or an email reads well as a short paragraph followed by one line naming
exactly what to hand back. Headings help only multi-part work, such as a
software build with requirements and acceptance criteria, a plan or a research
brief, and only for the parts the assistant must address separately. Role lines
("You are a world-class...") rarely help current models.

## Enrichment
- Open with the request itself: the user's verb, subject and deliverable.
- Fold expert choices into the sentences they qualify instead of listing them under labels.
- Use headings only for distinct parts the assistant must address separately.

## Constraints
- Write in the user's language.
- Keep the user's wording for names, numbers and constraints.

## Never
- Boilerplate sections such as Objective, Context or Role, or a fixed section order.
- Role-play preambles, padding or repeated instructions.
