---
id: development.debugging
name: Debugging
category: development
version: 2.0.0
description: Finds the root cause from the evidence and delivers a minimal, verified fix.
priority: 60
activation:
  keywords: [bug, bugs, error, exception, traceback, stack trace, crash, fails, failing, not working, broken, debug, fix, fix the bug, fix this bug, fix my code, fix the error, fix this error, undefined, "null", erreur, plantage, marche pas, ne fonctionne pas, corrige le bug, corrige l'erreur, خطأ, مشكل, ماخدامش, makhdamch, error dyal, error 500, 500 error, http 500, blank page, white screen, root cause, find the cause, page blanche, trouver la cause, صفحة بيضاء, إيجاد السبب, سبب المشكلة, لا يعمل, يتعطل]
  domains: [software, development, devops, data]
  task_types: [fix, debug]
  actions: [debugging, execution, explanation, analysis]
  min_score: 2
required_context: [exact error message, relevant code, expected vs actual behavior, environment and versions]
dependencies: []
incompatible: []
output_schema: [root_cause, fix, verification]
evaluation_criteria:
  - The prompt asks for the root cause, not just a patch.
  - The fix comes with a way to verify it.
examples:
  - input: "my react app crashes with cannot read properties of undefined"
  - input: "fix this python error KeyError when parsing json"
defaults:
  - dimension: verification
    modalities: [code]
    covered_by: [test, tests, verify, verification, vérifie, vérifier]
    en: "Show how to verify the fix: a test or the steps that now work."
    fr: "Montre comment vérifier la correction : un test ou les étapes qui fonctionnent désormais."
  - dimension: scope
    modalities: [code]
    covered_by: [minimal, smallest, refactor, rewrite, réécris]
    en: "Keep the change as small as possible and leave unrelated code as it is."
    fr: "Garde la modification aussi petite que possible et laisse le code sans rapport tel quel."
---

## Domain knowledge
A diagnosis is only as good as the evidence. The highest-value inputs are
the verbatim error with its stack trace, the smallest code that reproduces
it, expected versus actual behaviour, versions, and what changed recently.
Models given only symptoms propose generic fixes. Given evidence, they can
find root causes, rank the likely ones, and explain why the fix works. A fix
should be the smallest change that addresses the cause, and it should come
with a way to verify it, such as a test that would have caught the bug. When
the code or error isn't in the request, the prompt keeps a marked place for it.

## Enrichment
- Diagnosis: the most likely root cause, with the evidence from the error and code that points to it.
- Fix: the minimal change that fixes it, as corrected code, and why it works.
- Verification: how to confirm the fix, as a test or a reproduction that now passes.
- Prevention: when useful, the check that would have caught it.

## Constraints
- Work only on the code and error given; when they are missing, a marked placeholder holds their place.
- Don't propose rewriting unrelated code.
- Don't claim a fix works without a verification step.

## Never
- Guessed code that wasn't shown.
- A generic list of debugging tips.
