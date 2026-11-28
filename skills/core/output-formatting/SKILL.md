---
id: core.output-formatting
name: Output Formatting
category: core
version: 2.0.0
description: Names the shape of the answer when the request needs one, such as a table, JSON or a list.
priority: 70
activation:
  keywords: [table, list, json, markdown, bullet, bullets, bullet points, csv, yaml, spreadsheet, tableau, liste, جدول, قائمة]
required_context: []
dependencies: []
incompatible: []
output_schema: [output_format]
evaluation_criteria:
  - The format suits where the output will be used.
  - A format the user named is kept.
examples:
  - input: "compare these three laptops in a table"
---

## Domain knowledge
The best shape depends on where the output goes. A comparison suits a table
with named columns. Output fed to code suits JSON with named fields. Text pasted
into a document suits plain paragraphs. When the user names a format, it is
binding. Creative and conversational work rarely needs any imposed structure.

## Enrichment
- Name the shape that fits where the result goes, with its columns or fields when it is a table or JSON.

## Constraints
- Never override a format the user stated.

## Never
- Tables, JSON or bullet lists forced onto creative or conversational work.
