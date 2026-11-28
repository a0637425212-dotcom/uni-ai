---
id: development.frontend-development
name: Frontend Development
category: development
version: 2.0.0
description: UI components with their states, accessibility, responsive behaviour and a typed, idiomatic stack.
priority: 50
activation:
  keywords: [react, next.js, nextjs, vue, svelte, angular, component, components, frontend, front-end, ui component, css, tailwind, html, landing page code, responsive, date picker, form, composant, composants, interface, واجهة, مكون, frontend dyal]
  domains: [software, development, design]
  task_types: [create, fix, rewrite]
  min_score: 2
required_context: [framework and version, data source]
dependencies: []
incompatible: []
output_schema: [component_code, usage_example]
evaluation_criteria:
  - Loading, empty, error and disabled states and accessibility are covered.
  - The user's stack is kept, and the code is idiomatic for it.
examples:
  - input: "build a react pricing table component with tailwind"
defaults:
  - dimension: states
    modalities: [code]
    covered_by: [loading, empty state, error state, disabled, états]
    en: "Cover the loading, empty, error and disabled states, not only the happy path."
    fr: "Couvre les états de chargement, vide, erreur et désactivé, pas seulement le cas nominal."
  - dimension: accessibility
    modalities: [code]
    covered_by: [accessible, accessibility, a11y, aria, screen reader, accessibilité, lecteur d'écran]
    en: "Make it accessible: semantic HTML, full keyboard support and visible focus."
    fr: "Rends-le accessible : HTML sémantique, navigation complète au clavier et focus visible."
  - dimension: responsive
    modalities: [code]
    covered_by: [responsive, mobile, breakpoint, breakpoints, tablet, tablette, desktop]
    en: "Make it responsive, from small phones to wide screens."
    fr: "Rends-le responsive, des petits téléphones aux grands écrans."
  - dimension: types and usage
    modalities: [code]
    covered_by: [usage example, exemple d'utilisation, storybook, props]
    en: "Type the props and include a short usage example."
    fr: "Type les props et ajoute un court exemple d'utilisation."
---

## Domain knowledge
Frontend requests underspecify the states. A component that only covers the
happy path isn't done. It also needs loading, empty, error and disabled
states, plus keyboard and screen-reader support (semantic elements first, ARIA
only where native elements fall short, visible focus, a logical tab order) and
responsive behaviour across breakpoints. Framework versions matter: React 19
versus 18 and the Next.js App Router versus the Pages Router change the
idiomatic code. Typed props and a usage example make a component usable at once.
A design request for a page or screen is best answered as a working prototype.

## Enrichment
- States: loading, empty, error and disabled, not only the happy path.
- Accessibility: semantic HTML, full keyboard operation, visible focus, ARIA only where needed.
- Responsive: behaviour from small phones to wide screens, at the breakpoints this layout needs.
- Types and usage: typed props, TypeScript when the stack uses it, and a short usage example.
- Stack: the user's framework and version; when open, the current stable idiom of that framework.

## Constraints
- No new libraries unless the user allows them.
- No placeholder logic presented as complete.

## Never
- A specification or a description of the UI in place of the code.
- A library the user excluded.
