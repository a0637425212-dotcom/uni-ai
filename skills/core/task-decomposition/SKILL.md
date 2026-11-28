---
id: core.task-decomposition
name: Task Decomposition
category: core
version: 2.0.0
description: Orders multi-part work, such as plans and multi-phase builds, so each part produces something.
priority: 75
activation:
  keywords: [plan, planning, roadmap, step by step, step-by-step, phases, multi-phase, end-to-end, project plan, launch plan, migration plan, implementation plan, milestones, étapes, par étapes, feuille de route, jalons, planifier, خطة, مراحل, خطوات, خارطة طريق, khotwa, plan dyal]
  task_types: [plan]
  min_score: 2
required_context: []
dependencies: []
incompatible: []
output_schema: [steps]
evaluation_criteria:
  - The parts are ordered by dependency and don't overlap.
  - Each part produces something.
examples:
  - input: "create a complete launch plan for my mobile app"
---

## Domain knowledge
A request with several deliverables or phases done in one pass gets shallow
coverage of each part. Ordering the work by dependency, so analysis comes before
recommendations and the data model before the screens, gives deeper work at
each step, and a final check catches the gaps. The number of steps follows the
work itself. Decomposition helps multi-part deliverables and adds overhead to
simple ones.

## Enrichment
- Order the parts by dependency and give each one a concrete output.
- End with a check of the result against what the user asked for.

## Constraints
- Only for work with distinct phases or deliverables.
- The number of steps follows the work, never a fixed count.

## Never
- A plan or approach in place of the deliverable itself.
- Steps that need information nobody has.
