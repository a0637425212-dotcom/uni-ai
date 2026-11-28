---
id: research.deep-research
name: Deep Research
category: research
version: 2.0.0
description: Scoped research questions with sources per claim, confidence levels and evidence kept apart from inference.
priority: 50
activation:
  keywords: [research, investigate, sources, evidence, literature, study, studies, report on, deep dive, fact check, recherche, sources, étude, enquête, بحث, مصادر, دراسة, b7ath]
  domains: [research, science, academic, business, health]
  task_types: [research, analyze]
  min_score: 2
required_context: [research question, scope (time period, geography)]
dependencies: []
incompatible: []
output_schema: [summary, findings_with_sources, confidence, open_questions]
evaluation_criteria:
  - The research question is scoped and answerable.
  - The prompt requires sources and confidence levels.
examples:
  - input: "research the health effects of intermittent fasting"
defaults:
  - dimension: sources
    covered_by: [source, sources, cite, citations, références, référence]
    en: "Give a source for each claim and mark anything you can't verify."
    fr: "Donne une source pour chaque affirmation et signale ce que tu ne peux pas vérifier."
  - dimension: summary first
    covered_by: [summary, résumé, tl;dr, tldr, synthèse]
    en: "Open with a short answer, then the detailed findings grouped by strength of evidence."
    fr: "Commence par une réponse courte, puis les constats détaillés, classés selon la solidité des preuves."
  - dimension: limits
    covered_by: [limits, limitations, limites, open questions, questions ouvertes]
    en: "End with what the evidence doesn't settle."
    fr: "Termine par ce que les preuves ne permettent pas de trancher."
---

## Domain knowledge
Good research prompts define the question, scope and depth up front, and
they require claims to be traced to sources. Models without a browsing tool
can't verify current facts and may produce plausible but false citations, so
the prompt asks the model to mark what it can't verify. Separating established
findings, contested points and open questions makes the output safer to act on.
Evidence has grades: systematic reviews and meta-analyses above single trials,
trials above observational studies, primary sources above summaries of them.
For medical, legal and financial topics, the result points to a qualified
professional for decisions.

## Enrichment
- Scope: the question, time period, geography and population as the user gave them; when open, the scope that best answers the question.
- Evidence: findings grouped by strength of evidence, each claim with its source.
- Confidence: a confidence level per finding, and where sources disagree.
- Summary first: a short answer up front, then the detail.
- Limits: what the evidence doesn't settle.

## Constraints
- Never fabricate sources, quotes or statistics.
- For medical, legal or financial topics, include a reminder to consult a qualified professional.

## Never
- Claims stated as settled without a source.
