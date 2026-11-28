---
id: data.sql
name: SQL
category: data
version: 1.0.0
description: Writes, optimises and explains SQL on the user's own schema and database, without invented tables or columns.
priority: 60
activation:
  keywords: [sql, sql query, sql queries, requête sql, requêtes sql, استعلام, join, left join, inner join, group by, window function, cte, subquery, stored procedure, procédure stockée, sqlite, postgres, postgresql, mysql, mariadb, sql server, t-sql, tsql, bigquery, duckdb, execution plan, plan d'exécution, slow query, requête lente]
  domains: [data, software]
  task_types: [create, fix, rewrite, explain, analyze]
  actions: [generation, execution, transformation, debugging, explanation, analysis]
  # 4: "join our club" or "group by age" plus a task match must not be enough.
  min_score: 4
required_context: [table and column names, database and version, expected result]
dependencies: []
incompatible: [marketing.audience-research]
output_schema: [query, names_used, placeholders, dialect_notes]
evaluation_criteria:
  - Every table and column comes from the user, or is a marked placeholder listed for them.
  - The query is written for the database the user named, or flags what differs by dialect.
  - Join cardinality, NULLs and date boundaries are handled explicitly.
examples:
  - input: "Write a SQL query for the top 10 customers by revenue"
  - input: "Optimize this SQL query"
  - input: "Écris une requête SQL qui calcule le panier moyen par mois"
defaults:
  - dimension: names
    modalities: [code]
    actions: [generation, execution, transformation, debugging]
    covered_by: [schema, schéma, table, tables, column, columns, colonne, colonnes, create table, جدول, جداول]
    en: "Use only the tables and columns I give. If you need one I haven't given, use a clearly marked placeholder and list the placeholders after the query so I can replace them."
    fr: "N'utilise que les tables et les colonnes que je donne. S'il t'en faut une que je n'ai pas donnée, mets un nom provisoire clairement signalé et liste ces noms après la requête pour que je les remplace."
  - dimension: same results
    modalities: [code]
    actions: [transformation, debugging]
    when_any: [optimize, optimise, optimiser, optimization, optimisation, slow, faster, performance, lent, lente, rapide, accélère, accélérer, speed up, refactor]
    covered_by: [execution plan, explain analyze, plan d'exécution]
    en: "Keep the results exactly the same, and say what makes it faster: the index it can use, filters on raw columns, fewer passes over large tables."
    fr: "Garde exactement les mêmes résultats et explique ce qui la rend plus rapide : l'index qu'elle peut utiliser, des filtres sur les colonnes brutes, moins de passages sur les grandes tables."
  - dimension: dialect
    modalities: [code]
    actions: [generation, execution, transformation, debugging]
    covered_by: [sqlite, postgres, postgresql, mysql, mariadb, sql server, t-sql, tsql, bigquery, snowflake, oracle, duckdb, redshift, databricks, spark sql, athena, trino, presto]
    en: "I haven't said which database runs it: write standard SQL and point out any part whose syntax differs between databases."
    fr: "Je n'ai pas précisé la base de données : écris du SQL standard et signale toute partie dont la syntaxe change d'une base à l'autre."
  - dimension: correctness
    modalities: [code]
    actions: [generation, execution]
    covered_by: ["null", nulls, duplicate, duplicates, doublon, doublons]
    en: "Handle NULLs and rows duplicated by joins explicitly, and use half-open date ranges (>= start, < next start) for periods."
    fr: "Traite explicitement les NULL et les lignes dupliquées par les jointures, et utilise des intervalles de dates semi-ouverts (>= début, < début suivant) pour les périodes."
---

## Domain knowledge
SQL is declarative: the query states the result and the engine plans how to
get it. The common correctness traps are joins that multiply rows before an
aggregate, NULLs that drop out of comparisons and averages, a WHERE filter on
the right-hand table that turns a LEFT JOIN into an inner join, and date
ranges that miss the last day; half-open ranges (>= start and < next start)
avoid the last one. Dialects differ in date and string functions, LIMIT versus
TOP or FETCH, upserts and window-function support, so a query written for
PostgreSQL may not run on SQL Server or SQLite. Performance work starts from
the execution plan: filters on raw indexed columns (sargable predicates),
fewer passes over large tables, and an index that matches the filter and join
keys. An optimised query must return exactly the rows the original returned.
Without the user's schema, any table or column name is a guess.

## Enrichment
- Names: only the tables and columns the user gave; any other name is a marked placeholder, listed after the query.
- Dialect: the database the user named, or standard SQL with the dialect-specific parts pointed out.
- Correctness: join cardinality, NULL handling and date boundaries made explicit.
- Readability: CTEs for steps and explicit column lists instead of SELECT *.
- Optimisation: unchanged results, the reason it is faster, and the index or plan change it relies on.

## Constraints
- No table, column or data presented as the user's unless the user gave it.
- No speed-up claimed as measured without the user's plan or timings.

## Never
- A SQL tutorial the user didn't ask for.
- An invented query in place of the one the user means to paste.
