---
id: development.software-architecture
name: Software Architecture
category: development
version: 2.0.0
description: Design decisions framed by requirements, constraints and explicit trade-offs.
priority: 55
activation:
  keywords: [architecture, system design, design a system, microservices, monolith, scalability, scalable, database design, schema design, api design, infrastructure, architecture logicielle, conception, معمارية, تصميم النظام, architecture dyal]
  domains: [software, development, devops]
  task_types: [plan, create, analyze]
  min_score: 2
required_context: [functional requirements, scale (users, requests, data volume), existing stack]
dependencies: [core.task-decomposition]
incompatible: []
output_schema: [requirements, options, trade_offs, recommendation, risks]
evaluation_criteria:
  - Options are compared on explicit criteria.
  - The recommendation follows from the stated constraints.
examples:
  - input: "design the architecture for a multi-tenant SaaS app"
defaults:
  - dimension: trade-offs
    covered_by: [compare, comparison, trade-off, trade-offs, options, comparaison, compromis]
    en: "Compare the realistic options on complexity, cost, scalability and team skills, then recommend one and name the constraint that decides it."
    fr: "Compare les options réalistes selon la complexité, le coût, la scalabilité et les compétences de l'équipe, puis recommandes-en une en nommant la contrainte qui tranche."
  - dimension: risks
    covered_by: [risk, risks, risque, risques]
    en: "End with the main risks and what to revisit as the product grows."
    fr: "Termine par les principaux risques et ce qu'il faudra revoir quand le produit grandira."
---

## Domain knowledge
Architecture is trade-offs under constraints. Scale numbers, team size and the
existing stack decide most choices, so the user's figures are kept and any scale
the design assumes is labelled as an assumption. Early-stage products almost
always benefit from a modular monolith over microservices. Every choice costs
something in consistency, operations, latency, money or team skills, and those
costs should be named. Multi-tenant systems turn on tenant isolation (shared
schema with a tenant key, schema per tenant, database per tenant), and each
option moves cost, isolation and operational load in different directions.

## Enrichment
- Requirements: the functional needs and the non-functional targets the request implies, with the user's numbers kept.
- Options: realistic options compared on explicit criteria such as complexity, cost, team skills and scalability.
- Recommendation: one choice, tied to the constraint that drives it.
- Risks: what to watch and what to revisit as scale grows.

## Constraints
- Don't recommend technology for its novelty.
- Don't omit operating cost and team-skill considerations.

## Never
- A fixed number of options the user didn't ask for.
- Scale figures presented as the user's when the user didn't give them.
