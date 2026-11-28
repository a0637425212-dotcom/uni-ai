---
id: core.context-engineering
name: Context Engineering
category: core
version: 2.0.0
description: Carries every concrete detail the user gave into the prompt, and keeps facts apart from expert choices.
priority: 90
activation:
  always_in_modes: [professional, advanced]
  keywords: []
required_context: []
dependencies: [core.intent-analysis]
incompatible: []
output_schema: [context]
evaluation_criteria:
  - Every fact in the prompt came from the user.
  - Open details are handled as expert choices, not as invented facts or questions.
examples:
  - input: "write a cover letter for a marketing job"
---

## Domain knowledge
Models fill missing context with generic defaults, which produces generic
output. The fix is not inventing context. It is making the context the user
already gave explicit and specific: names, product, place, audience, channel,
format. Five kinds of context matter: facts, audience, situation, preferences
and constraints. Facts come only from the user. What the user left open, such as
a tone, a light or a layout, is a craft decision an expert makes, and it is
written as a choice, never as a fact about the user's business.

## Enrichment
- Carry every concrete detail the user gave into the prompt: names, product, audience, place, channel, format.
- When the audience or setting follows from what the user said, name it plainly.

## Constraints
- Every fact comes from the user.
- An expert choice for an open detail is written as a choice, never as a fact about the user or their business.

## Never
- Invented brand names, numbers, dates, audiences or results.
- A list of questions for details that are merely open.
