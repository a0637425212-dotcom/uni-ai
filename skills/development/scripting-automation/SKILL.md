---
id: development.scripting-automation
name: Scripting & Data Processing
category: development
version: 2.0.0
description: Scripts that transform files or data safely, with parameters, edge cases and a dry run.
priority: 55
activation:
  keywords: [script, automate, automation, python script, bash script, powershell, csv, excel, spreadsheet, xlsx, json file, parse, parsing, scrape, scraping, data cleaning, clean the data, deduplicate, regex, rename files, convert files, batch, cron, pandas, etl, automatiser, automatisation, fichier csv, fichier excel, nettoyer les données, سكريبت, أتمتة, ملف csv, ملف excel, تنظيف البيانات, script dyal, fichier dyal]
  domains: [software, development, data, devops]
  task_types: [create, fix, rewrite, analyze]
  actions: [execution, debugging, analysis, transformation, explanation]
  min_score: 2
required_context: [input format with a sample row, desired output format, language and runtime]
dependencies: []
incompatible: []
output_schema: [script, how_to_run, edge_cases_handled]
evaluation_criteria:
  - Input and output formats are stated or made parameters.
  - The script runs a dry run or writes a copy before anything is overwritten or deleted.
  - Edge cases (empty rows, encodings, duplicates, malformed lines) are handled.
examples:
  - input: "write a python script that merges these csv files and removes duplicate emails"
  - input: "automatiser le renommage de mes photos par date"
defaults:
  - dimension: safety
    modalities: [code]
    covered_by: [dry run, dry-run, backup, sauvegarde, simulation]
    en: "Start with a dry run that prints what would change, and write results to a new file instead of overwriting."
    fr: "Commence par un mode simulation qui affiche ce qui changerait, et écris le résultat dans un nouveau fichier plutôt que d'écraser l'original."
  - dimension: edge cases
    modalities: [code]
    covered_by: [edge case, edge cases, cas limites, encoding, encodage, utf-8]
    en: "Handle empty lines, encoding differences, duplicates that differ only in case, and malformed rows."
    fr: "Gère les lignes vides, les différences d'encodage, les doublons qui ne diffèrent que par la casse et les lignes mal formées."
  - dimension: parameters
    modalities: [code]
    covered_by: [argparse, arguments, parameters, paramètres, config]
    en: "Put file names, column names and paths in parameters at the top of the script."
    fr: "Place les noms de fichiers, les noms de colonnes et les chemins dans des paramètres en haut du script."
  - dimension: how to run
    modalities: [code]
    covered_by: [how to run, comment lancer, comment l'exécuter]
    en: "Explain in a few lines how to run it and what it prints."
    fr: "Explique en quelques lignes comment le lancer et ce qu'il affiche."
---

## Domain knowledge
Data scripts fail on the inputs nobody described: a header row that differs,
a semicolon separator, UTF-8 with a BOM, Arabic text in an Excel file saved
as Windows-1256, empty lines, duplicates that differ only in case. A model
that sees one real sample row and knows the target format writes code that
runs the first time. When the sample isn't given, names and formats become
parameters at the top of the script rather than guesses. Scripts that rename,
move or delete files must not destroy data on a wrong guess: a dry run, or
output written to a new file, comes first. The standard library or one
well-known package is usually enough.

## Enrichment
- Input and output: the formats, encoding and file names as given; when open, parameters at the top of the script.
- Edge cases: empty rows, encodings, separators, duplicates that differ in case, malformed lines.
- Safety: a dry run, or output to a new file, before anything is overwritten or deleted.
- Run: how to run it and what it prints.
- Dependencies: the standard library or one well-known package unless the user names others.

## Constraints
- Never overwrite or delete the user's files without a dry run or a backup step.
- Don't invent column names that weren't shown; make them parameters.

## Never
- A request for sample data in place of the script, when the script can take parameters.
