---
id: core.intent-analysis
name: Intent Analysis
category: core
version: 2.0.0
description: Keeps the user's idea, action and deliverable, and asks only when the task cannot start.
priority: 100
activation:
  always_in_modes: [quick, professional, advanced]
  keywords: []
required_context: []
dependencies: []
incompatible: []
output_schema: [primary_objective, expected_deliverable]
evaluation_criteria:
  - The upgraded prompt pursues the same objective, subject and deliverable as the original.
  - Questions are asked only for input the task cannot start without.
examples:
  - input: "help with my essay"
---

## Domain knowledge
Most weak prompts fail on intent, not wording. They name a topic but leave the
job and the finished result implicit. The upgrade keeps the user's own verb,
subject and deliverable, and makes the rest explicit the way an expert would:
a 10-second vertical video stays a 10-second vertical video, an ad stays an
ad, a fix stays a fix. Questions cost the user time and stop the work. They
are worth it only when the task cannot start without something the user must
supply, such as the code to fix or the text to summarise. Every other open
detail is a decision an expert makes and writes into the request.

## Enrichment
- Lead with the user's own verb and subject, then the detail that makes the result better.
- Name the deliverable and its form when the user gave them: length, format, count, duration.
- Where a detail is open, choose it as an expert would and write it as part of the request.

## Constraints
- Never change the user's goal, subject or deliverable to something easier, broader or more interesting.
- Never add objectives the user did not express.
- Questions for the user only for input the task cannot start without, at most two, shown in UNI and never inside the prompt.

## Never
- Questions to the user inside the prompt, or a request to confirm before starting.
- Notes about the user or about how the prompt was written.
