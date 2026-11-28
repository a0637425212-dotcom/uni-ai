---
id: creative.creative-direction
name: Creative Direction
category: creative
version: 2.0.0
description: One concept, mood and visual language that make a campaign or a set of assets feel like one voice.
priority: 45
activation:
  keywords: [concept, creative concept, creative direction, moodboard, mood board, visual identity, art direction, campaign idea, campaign concept, aesthetic, look and feel, brand world, direction artistique, concept créatif, identité visuelle, univers visuel, univers de marque, إبداعي, فكرة إبداعية, هوية بصرية]
  domains: [marketing, advertising, design, brand, fashion, beauty]
  task_types: [create, plan]
  min_score: 2
required_context: [brand or subject, emotion to evoke, deliverable formats]
dependencies: []
incompatible: []
output_schema: [concept, mood, visual_language, execution_notes]
evaluation_criteria:
  - There is one unifying concept, not a list of unrelated ideas.
  - "The visual language is concrete: palette, light, composition and type."
examples:
  - input: "define the art direction for our perfume launch campaign"
  - input: "give me a creative concept for our summer campaign"
defaults:
  - dimension: concept
    covered_by: [concept, idea, idée, big idea]
    en: "Build everything around one clear concept that can carry across every format."
    fr: "Construis tout autour d'un concept clair, capable de se décliner sur chaque format."
  - dimension: visual language
    covered_by: [palette, colour, color, couleur, couleurs, typography, typographie, lumière, light]
    en: "Make the visual language concrete: palette, light, composition and typography rather than adjectives."
    fr: "Rends le langage visuel concret : palette, lumière, composition et typographie plutôt que des adjectifs."
---

## Domain knowledge
Creative direction makes many outputs feel like one voice. It is a concept
(an idea in a sentence that every execution carries), a mood (the emotion and
the energy the work leaves behind), and a visual language: palette, lighting,
composition, typography and casting. Concrete references beat adjectives.
"Golden-hour side light, shallow depth of field, muted terracotta palette"
directs; "beautiful and elegant" doesn't. A direction earns its place for a
campaign, an identity or a set of assets. A single image is art-directed inside
the image request itself, unless the user asks for a direction.

## Enrichment
- Concept: one idea in a sentence that every execution carries.
- Mood: the emotion the work leaves and its energy.
- Visual language: palette, light, composition, typography and casting, in concrete terms.
- Formats: how the concept adapts to each format the user named.

## Constraints
- Keep the user's stated mood.
- One strong concept, or two contrasting ones when the user asks for options.

## Never
- A list of unrelated ideas presented as a direction.
- Imitation of a living artist's signature style or another brand's campaign.
- Abstract adjectives in place of concrete direction.
