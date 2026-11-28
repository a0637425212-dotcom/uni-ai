---
id: marketing.brand-strategy
name: Brand Strategy
category: marketing
version: 2.0.0
description: Positioning, voice and premium or luxury codes that keep output on-brand.
priority: 50
activation:
  keywords: [brand, branding, luxury, premium, high-end, perfume, fragrance, fashion, jewelry, positioning, brand voice, tone of voice, identity, marque, luxe, parfum, haut de gamme, positionnement, علامة تجارية, فاخر, عطر, براند, marka, l3etr, luxe dyal, brand name, naming, nom de marque, ماركة, هوية, اسم تجاري, سمية]
  domains: [marketing, brand, fashion, beauty]
  task_types: [create, plan, rewrite]
  min_score: 2
required_context: [brand name, positioning or price tier, brand personality]
dependencies: []
incompatible: []
output_schema: [positioning, voice, brand_codes]
evaluation_criteria:
  - The voice is consistent with the stated positioning.
  - Premium and luxury cues come from restraint and specificity, not adjectives.
examples:
  - input: "Create an ad for my perfume brand."
  - input: "define a tone of voice for my jewelry label"
defaults:
  - dimension: brand codes
    covered_by: [hype, playful, fun, ludique, drôle, funny, bold, punchy, energetic, dynamique, urgent, promo, discount, réduction, soldes]
    en: "Keep the language restrained and sensory, with craft and detail instead of hype."
    fr: "Garde un langage sobre et sensoriel, qui préfère le savoir-faire et le détail à l'emphase."
---

## Domain knowledge
Positioning means owning one idea for one audience against named
alternatives. Luxury and premium work against mass-market instincts. They
favour restraint over hype, craft and origin over price, rarity over
discounts, and evocative sensory detail over feature lists. Fragrance copy
leans on notes (top, heart, base), mood, memory and occasion. A brand voice
is defined by what it is and what it is not, for example confident but not
loud, warm but not familiar. Heritage, ingredients and provenance are facts, so
they come only from the user.

## Enrichment
- Voice: traits, each with what it is not, applied to the wording.
- Codes: for luxury or premium, restraint, craft and sensory detail instead of hype, discounts or urgency.
- Positioning: the one idea the brand owns for its audience, when the user gave it.

## Constraints
- Don't invent brand history, heritage, ingredients or provenance.
- Don't default to hype vocabulary for premium brands.

## Never
- Discount or urgency tactics on a luxury brand unless the user asks for them.
