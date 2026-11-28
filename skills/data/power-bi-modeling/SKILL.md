---
id: data.power-bi-modeling
name: Power BI Semantic Modeling
category: data
version: 1.0.0
description: Shapes Power BI semantic models as star schemas with sound relationships, a date table and stated assumptions.
priority: 58
activation:
  # One form per word: the matcher already finds the plural ("relationship" matches "relationships").
  keywords: [power bi, powerbi, semantic model, data model, star schema, snowflake schema, fact table, dimension table, relationship, cardinality, bidirectional, cross filter, cross-filter, many-to-many, date table, tmdl, pbip, power query, directquery, direct lake, import mode, composite model, row-level security, rls, report slow, slow report, performance analyzer, modèle sémantique, modèle de données, schéma en étoile, modèle en étoile, table de faits, tables de faits, table de dimension, tables de dimension, relation, bidirectionnel, table de dates, rapport lent]
  domains: [data]
  task_types: [create, explain, analyze, fix, plan]
  actions: [generation, design, execution, planning, explanation, analysis, debugging]
  # 4: a generic word ("relations", "relationship") plus a task match must not be enough.
  min_score: 4
required_context: [source tables, report questions]
dependencies: []
incompatible: []
output_schema: [tables, relationships, date_table, assumptions]
evaluation_criteria:
  - Facts and dimensions are named with their grain and keys.
  - Any bidirectional or many-to-many relationship comes with its reason.
  - Tables and fields the user didn't describe are listed as assumptions.
examples:
  - input: "Crée un modèle en étoile pour mon rapport Power BI"
  - input: "Should I use bidirectional filtering on my Power BI relationships?"
  - input: "Why is my Power BI report slow?"
defaults:
  - dimension: star schema
    actions: [generation, design, execution, planning]
    # Words about shaping a model. Not "model" or "tables" alone: "In my Power BI model … write a DAX measure"
    # describes a model that exists (first live A/B run, 2026-11-27).
    when_any: [data model, semantic model, star schema, schema, schéma, modèle de données, modèle sémantique, modèle en étoile, schéma en étoile, étoile, star, fact table, fact tables, table de faits, tables de faits, dimension table, dimension tables, table de dimension]
    covered_by: [star schema, schéma en étoile, modèle en étoile, snowflake schema, flocon]
    en: "Shape it as a star schema: fact tables at one stated grain, dimension tables around them, one-to-many relationships on single-column keys."
    fr: "Organise-le en schéma en étoile : des tables de faits à un grain précisé, des tables de dimensions autour, des relations un-à-plusieurs sur des clés à une seule colonne."
  - dimension: filter direction
    actions: [generation, design, execution, planning]
    when_any: [data model, semantic model, star schema, schema, schéma, modèle de données, modèle sémantique, modèle en étoile, schéma en étoile, étoile, star, fact table, fact tables, table de faits, tables de faits, dimension table, dimension tables, table de dimension, relationship, relationships, relation, relations]
    covered_by: [bidirectional, bidirectionnel, both directions, deux sens, many-to-many, plusieurs-à-plusieurs, cardinality, cardinalité]
    en: "Keep relationships single-direction from dimension to fact, and name any place that needs both directions or many-to-many, with the reason."
    fr: "Garde des relations à sens unique, de la dimension vers les faits, et signale tout endroit qui demande les deux sens ou du plusieurs-à-plusieurs, avec la raison."
  - dimension: date table
    actions: [generation, design, execution, planning]
    when_any: [data model, semantic model, star schema, schema, schéma, modèle de données, modèle sémantique, modèle en étoile, schéma en étoile, étoile, star, fact table, fact tables, table de faits, tables de faits, dimension table, dimension tables, table de dimension]
    covered_by: [date table, table de dates, calendar, calendrier]
    en: "Include a date table, marked as the date table and related to each fact table's date."
    fr: "Ajoute une table de dates, marquée comme table de dates et reliée à la date de chaque table de faits."
  - dimension: assumptions
    actions: [generation, design, execution, planning]
    when_any: [data model, semantic model, star schema, schema, schéma, modèle de données, modèle sémantique, modèle en étoile, schéma en étoile, étoile, star, fact table, fact tables, table de faits, tables de faits, dimension table, dimension tables, table de dimension]
    covered_by: [columns, colonnes, fields, champs]
    en: "List the source tables and fields you assume, marked as assumptions for me to confirm."
    fr: "Liste les tables et les champs sources que tu supposes, signalés comme hypothèses à confirmer."
  - dimension: performance
    actions: [explanation, analysis, debugging, generation]
    when_any: [slow, slower, lent, lente, lents, performance, refresh, actualisation, faster, plus rapide]
    covered_by: [performance analyzer, analyseur de performances]
    en: "Go from the model (cardinality, relationships, storage mode) to the DAX to the visuals, and say how to measure each, starting with Performance Analyzer in Power BI Desktop."
    fr: "Va du modèle (cardinalité, relations, mode de stockage) au DAX puis aux visuels, et indique comment mesurer chaque étape, en commençant par l'Analyseur de performances de Power BI Desktop."
---

## Domain knowledge
Power BI's engine works best on a star schema: fact tables hold events or
snapshots at one grain, dimension tables hold the attributes used to filter
and group, and one-to-many relationships run from each dimension to the facts
on single-column keys. Single-direction filtering keeps results predictable.
Bidirectional and many-to-many relationships have real uses (bridge tables,
some security patterns) but can make filters ambiguous and queries slower.
Time intelligence needs a date table with one row per day, marked as the
date table. Import, DirectQuery and Direct Lake trade freshness against speed
and features. A slow report is usually the model first (high-cardinality
columns, wide tables, bidirectional filters), then heavy DAX, then the
visuals; Performance Analyzer in Power BI Desktop shows how long each
visual's query takes. A Power BI Project (PBIP) can store its semantic model
as TMDL, a text, indentation-based definition of the tables, columns,
measures and relationships.

## Enrichment
- Shape: the fact tables with their grain, the dimensions around them, keys and relationship direction.
- Date: a date table marked as such and related to each fact date.
- Exceptions: any bidirectional or many-to-many relationship, with the reason it is needed.
- Assumptions: source tables and fields the user didn't describe, listed for them to confirm.
- Performance: for a slow report, model causes first, then DAX, then visuals, with how to measure each.

## Constraints
- No source system, table, column or row count presented as the user's unless the user gave it.
- No claim about the user's licence, capacity or tenant settings.

## Never
- A tour of Power BI features.
