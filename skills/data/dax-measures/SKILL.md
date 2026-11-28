---
id: data.dax-measures
name: DAX Measures
category: data
version: 1.0.0
description: Writes, fixes and explains DAX measures on the user's own model, with no invented table, column or measure names.
priority: 62
activation:
  keywords: [dax, dax measure, dax formula, mesure dax, mesures dax, formule dax, calculated column, colonne calculée, colonnes calculées, time intelligence, calculate, calculatetable, sumx, averagex, totalytd, datesytd, dateadd, sameperiodlastyear, ytd, mtd, qtd, year over year, month over month, yoy, cumul annuel, cumul mensuel, power bi measure, mesure power bi]
  domains: [data]
  task_types: [create, fix, rewrite, explain, analyze]
  actions: [generation, execution, transformation, debugging, explanation, analysis]
  # 4: "calculate" or "ytd" plus a task match must not be enough.
  min_score: 4
required_context: [table and column names, existing measures, expected result]
dependencies: []
incompatible: [marketing.audience-research]
output_schema: [measure, names_used, placeholders, verification]
evaluation_criteria:
  - Every table, column and measure name comes from the user, or is a marked placeholder listed for them.
  - Ratios use DIVIDE; time logic runs on the date table.
  - The measure comes in a DAX code block with its format.
examples:
  - input: "Write a DAX measure for monthly revenue growth in Power BI"
  - input: "Écris une mesure DAX pour le cumul annuel du chiffre d'affaires"
  - input: "kteb liya DAX measure dyal lmabi3at kol chhar"
defaults:
  - dimension: names
    modalities: [code]
    actions: [generation, execution, transformation, debugging]
    covered_by: [table, tables, column, columns, colonne, colonnes, schema, schéma, tmdl, my model has, mon modèle, جدول, جداول]
    en: "Use only the table, column and measure names I give. If you need one I haven't given, use a clearly marked placeholder and list the placeholders after the code so I can replace them."
    fr: "N'utilise que les noms de tables, de colonnes et de mesures que je donne. S'il t'en faut un que je n'ai pas donné, mets un nom provisoire clairement signalé et liste ces noms après le code pour que je les remplace."
  - dimension: safe ratio
    modalities: [code]
    actions: [generation, execution, transformation, debugging]
    when_any: [growth, croissance, ratio, rate, taux, percentage, percent, pourcentage, margin, marge, share, average, moyenne, change, évolution, variation, versus, vs, per, par]
    covered_by: [divide, blank, zero, zéro, division]
    en: "Use DIVIDE for the ratio, so the measure returns blank instead of an error when the comparison value is zero or empty."
    fr: "Utilise DIVIDE pour le ratio, afin que la mesure renvoie une valeur vide plutôt qu'une erreur quand la valeur de comparaison est nulle ou absente."
  - dimension: date table
    modalities: [code]
    actions: [generation, execution, transformation, debugging]
    when_any: [month, monthly, months, year, yearly, ytd, mtd, qtd, yoy, quarter, quarterly, week, weekly, period, previous, last year, prior year, mois, mensuel, mensuelle, année, annuel, annuelle, cumul, trimestre, semaine, période, précédent, précédente, شهر, سنة, chhar, 3am]
    covered_by: [date table, dates table, table de dates, calendar, calendrier, "'date'"]
    en: "Base the time logic on the model's date table (marked as the date table and related to the fact table), not on the fact table's own date column, and say what the measure shows for the first period."
    fr: "Appuie la logique temporelle sur la table de dates du modèle (marquée comme table de dates et reliée à la table de faits), pas sur la colonne de date de la table de faits, et précise ce que la mesure affiche pour la première période."
  - dimension: format
    modalities: [code]
    actions: [generation, execution]
    covered_by: [format, format string, formatstring, percentage, percent, pourcentage]
    en: "Give the measure a clear name and the format that fits it (percentage, currency or whole number)."
    fr: "Donne à la mesure un nom clair et le format qui lui convient (pourcentage, devise ou nombre entier)."
---

## Domain knowledge
A DAX measure is evaluated in the filter context of each cell of a visual.
CALCULATE changes that context, and the time-intelligence functions
(DATEADD, SAMEPERIODLASTYEAR, TOTALYTD, DATESYTD) shift or widen it along a
date table: a table with a contiguous date column, normally marked as the
model's date table and related to the fact table. Variables (VAR ... RETURN)
are evaluated once and keep a measure readable. DIVIDE returns blank, or an
alternate result, instead of an error when the denominator is zero or blank.
Measures are computed at query time; calculated columns are stored row by row
at refresh, so most business logic belongs in measures. A measure request is
only answerable on the user's model: the tables, columns and existing
measures it builds on. Without them, any name in the answer is a guess, and
a guessed name that looks real is worse than a marked placeholder.

## Enrichment
- Names: only the tables, columns and measures the user gave; any other name is a marked placeholder, listed after the code.
- Definition: the measure in a DAX code block, with VAR for intermediate values and DIVIDE for any ratio.
- Time logic: for period comparisons, a time-intelligence function over the date table, and what the first period shows.
- Format: the measure's name and the format that fits it.
- Check: one way to verify the result, such as a total it should match in a table visual.

## Constraints
- No table, column, measure or business rule presented as the user's unless the user gave it.
- No numbers or results claimed for the user's data.

## Never
- A tutorial on DAX basics the user didn't ask for.
- A list of time-intelligence functions instead of the measure.
