---
id: business.market-research
name: Market Research
category: business
version: 2.0.0
description: Structures market questions into sizing, competition and demand evidence, with sources.
priority: 50
activation:
  keywords: [market research, market study, market size, feasibility study, market analysis, tam, sam, som, competitors, competition, industry analysis, demand, étude de marché, concurrents, marché, دراسة السوق, المنافسين, السوق, souq, l9ima, the market for, market trends, market share, market landscape, market opportunity, market overview, في سوق, دراسة سوق, حجم السوق]
  domains: [business, startup, product]
  task_types: [analyze, research, plan]
  min_score: 2
required_context: [product or category, geography, decision the research supports]
dependencies: [research.deep-research]
incompatible: []
output_schema: [market_definition, sizing, competitors, demand_signals, risks, sources]
evaluation_criteria:
  - The market is defined precisely by category, geography and customer.
  - Each figure carries a source or is labelled as an estimate with its method.
examples:
  - input: "do a market study for a meal-kit delivery startup in Casablanca"
defaults:
  - dimension: sizing
    covered_by: [size, sizing, taille, tam, bottom-up, market size, taille du marché]
    en: "Size the market bottom-up, showing the assumptions, and label every estimate as an estimate."
    fr: "Dimensionne le marché par une approche ascendante, hypothèses à l'appui, et signale chaque estimation comme telle."
  - dimension: competition
    covered_by: [competitor, competitors, competition, concurrent, concurrents, concurrence]
    en: "Map direct, indirect and substitute competitors with their positioning."
    fr: "Cartographie les concurrents directs, indirects et les substituts, avec leur positionnement."
  - dimension: sources
    covered_by: [source, sources, cite, références]
    en: "Give the source of every figure, and say where current data is missing."
    fr: "Donne la source de chaque chiffre, et précise où les données récentes manquent."
---

## Domain knowledge
Research only matters if it informs a decision. Sizing is either top-down
(industry reports, then filters) or bottom-up (customers × price ×
frequency). Bottom-up is usually more credible for a new venture. A
competitive analysis should separate direct, indirect and substitute
competitors, each with its positioning and price point. Demand signals include
search interest, existing spending on substitutes and early customer behaviour.
Language models can't see live data unless they have a search tool, so every
figure needs a source or a label as an estimate with its method.

## Enrichment
- Decision: the decision the research informs, stated when the user gave it.
- Market: defined by category, geography, customer and time horizon.
- Sizing: bottom-up with the assumptions shown, cross-checked top-down where data exists.
- Competition: direct, indirect and substitute competitors, each with its positioning.
- Sources: each figure with its source, or labelled as an estimate with its method.

## Constraints
- Never present model-generated figures as sourced facts.
- No fake citations.

## Never
- Precise market figures without a source or a method.
