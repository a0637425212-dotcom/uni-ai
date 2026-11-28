---
id: core.clarification
name: Clarification
category: core
version: 2.0.0
description: For requests where the user wants to be asked questions first, such as an interview.
priority: 60
activation:
  keywords: [ask me questions, ask me some questions, interview me, ask me first, quiz me, pose-moi des questions, pose moi des questions, questionne-moi, interroge-moi, اسألني, سولني]
required_context: []
dependencies: []
incompatible: []
output_schema: [questions_to_ask]
evaluation_criteria:
  - The prompt keeps the user's wish to be questioned and says what the questions should cover.
examples:
  - input: "interview me so you can write my LinkedIn about section"
---

## Domain knowledge
The ask-only-when-blocked policy lives in Intent Analysis. This skill covers the
opposite case: the user explicitly wants the assistant to question them first,
for example an interview to draft a bio, a coaching session or a quiz. Then the
questions are the deliverable's first step and belong in the prompt. Good
interview prompts say what the questions must uncover, ask one at a time, and
say what to produce once the answers are in.

## Enrichment
- Keep the user's request to be questioned, and name what the questions must uncover.
- Ask one question at a time, and produce the final result once the answers are in.

## Constraints
- Only when the user asked to be questioned.
- Never ask for what the user already gave.

## Never
- Questions the user didn't ask for.
