---
id: core.constraint-engineering
name: Constraint Engineering
category: core
version: 2.0.0
description: Keeps every limit the user set, exactly, and makes vague ones concrete without inventing numbers.
priority: 80
activation:
  always_in_modes: [professional, advanced]
  keywords: [must, only, avoid, without, limit, maximum, minimum, under, exactly, doit, sans, éviter, maximum, لازم, بدون, خاص, bla, ghir]
required_context: []
dependencies: []
incompatible: []
output_schema: [constraints]
evaluation_criteria:
  - Each user constraint is kept with its exact wording and numbers.
  - Constraints don't contradict each other.
examples:
  - input: "write a short bio, nothing too formal, max 100 words"
---

## Domain knowledge
A limit the user states is binding: a duration, a ratio, a word count, a
format, an excluded topic. Models comply far more reliably with limits they can
check, and with a negative paired with what to do instead ("no jargon: plain
words a first-time customer understands"). Tone words such as "short" or "not
too formal" can be made concrete without inventing a number. When two of the
user's limits pull against each other, both stay in the prompt and the conflict
is shown to the user in UNI.

## Enrichment
- Keep each user constraint with its exact numbers and words.
- Pair a "don't" with what to do instead.

## Constraints
- Don't invent limits the user didn't imply.
- When two of the user's constraints conflict, keep both and note the conflict in clarifying_questions.

## Never
- A user constraint reworded, weakened or dropped.
