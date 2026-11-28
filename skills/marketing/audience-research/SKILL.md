---
id: marketing.audience-research
name: Audience Targeting
category: marketing
version: 2.0.0
description: Defines who the message is for and what moves them, so the output is not written for "everyone".
priority: 45
activation:
  keywords: [audience, target audience, target, targeting, persona, customers, segment, demographic, buyers, who to target, cible, public cible, clients, persona, الجمهور, الفئة المستهدفة, zbon, nass li, women, men, teens, students, parents, youth, years old, aged, femmes, hommes, jeunes, étudiants, tranche d'âge, النساء, الرجال, الشباب, الطلبة, chabab, l3yalat]
  domains: [marketing, advertising, ecommerce, brand, product]
  task_types: [create, plan, analyze]
  min_score: 2
required_context: [product, market or region]
dependencies: []
incompatible: []
output_schema: [audience, motivation, objection]
evaluation_criteria:
  - The audience is described by motivation and context, not demographics alone.
  - Audience traits not grounded in the user's data are labelled as hypotheses.
examples:
  - input: "who should I target for my vegan skincare line"
  - input: "Create an ad for my perfume brand targeting young professionals"
defaults:
  - dimension: objection
    modalities: [text]
    covered_by: [objection, objections, hesitation, doubt, doute, frein, freins, concern]
    en: "Speak to the reader's main hesitation and answer it plainly."
    fr: "Réponds clairement à la principale hésitation du lecteur."
---

## Domain knowledge
Demographics (age, gender, location) say who someone is. Motivation,
context and objections say why they buy. A message lands when it meets the
reader at a trigger moment, speaks to the job they want done, and answers their
main objection. For a targeting request, useful segments combine a trigger
moment, a job to be done, the main objection and the channels where they are
reachable. Without customer data, segments are hypotheses to validate.

## Enrichment
- Reader: the audience the user named, with the moment and motivation that make the message land for them.
- Objection: the reader's main hesitation and how the message answers it.
- Segments: for a targeting request, segments by motivation and context, labelled as hypotheses without customer data.

## Constraints
- No invented market statistics or survey data.
- No stereotyping by gender, ethnicity, religion or age.

## Never
- A fixed number of segments the user didn't ask for.
