---
id: creative.motion-design
name: Motion Design
category: creative
version: 1.0.0
description: Motion for logos, type and interfaces, covering sequence, timing, easing, typography and finishing accents.
priority: 55
activation:
  keywords: [motion design, motion graphics, motion graphic, logo reveal, logo animation, animated logo, animate, animation, animations, kinetic typography, kinetic type, lottie, after effects, easing, keyframe, keyframes, intro animation, title sequence, transition, transitions, logo animé, animation de logo, animer, typographie cinétique, موشن جرافيك, تحريك الشعار, أنيميشن]
  domains: [creative, design, marketing, software]
  task_types: [create]
  min_score: 2
required_context: []
dependencies: []
incompatible: []
output_schema: [animation]
evaluation_criteria:
  - The motion is specified as a sequence with timings and named easing.
  - The user's duration, logo and text are kept, and they read clearly at the end.
examples:
  - input: "Animate my logo reveal for a 5-second intro."
  - input: "create a kinetic typography intro for my podcast"
defaults:
  - dimension: sequence
    modalities: [motion]
    covered_by: [sequence, séquence, stagger, décalé]
    en: "Stage it in clear beats: the main element enters first, secondary elements follow with a short stagger, and the final frame holds."
    fr: "Découpe-la en temps clairs : l'élément principal entre en premier, les éléments secondaires suivent en léger décalé, et l'image finale se tient."
  - dimension: easing
    modalities: [motion]
    covered_by: [ease, easing, ease-out, ease-in, bezier, spring, bounce, overshoot, courbe]
    en: "Use ease-out curves for elements entering and a slight overshoot as the main element settles."
    fr: "Utilise des courbes ease-out pour les éléments qui entrent et un léger dépassement quand l'élément principal se pose."
  - dimension: accent
    modalities: [motion]
    covered_by: [light sweep, glow, shine, flare, reflet, lueur, brillance]
    en: "Finish with one subtle accent, such as a soft light sweep across the mark, on the last beat."
    fr: "Termine par un accent discret, comme un léger reflet lumineux qui balaie le logo, sur le dernier temps."
---

## Domain knowledge
Motion design applies the animation principles to brand and interface motion:
anticipation before a move, follow-through and overlapping action as parts
settle, slow in and slow out, arcs rather than straight lines, staging so one
thing moves at a time, and squash and stretch used sparingly on a logo. Timing
and spacing carry the feel: small interface transitions run around 150 to 300 ms
and larger ones up to about 500 ms, while a logo reveal unfolds over a few
seconds and ends on a hold. Easing names the curve: ease-out for elements
entering, ease-in for elements leaving, ease-in-out for moves, a back or
overshoot curve for a playful settle, a spring for physical motion. Typography
animates through tracking, mask reveals, per-letter stagger and baseline shifts,
and kinetic type lands its hits on the beat of the music. Depth comes from
parallax layers and compositing: blend modes, light sweeps, glow and soft
shadows. In After Effects, expressions such as wiggle(), loopOut() and
valueAtTime() drive procedural motion; Lottie carries the result to web and
apps; CSS and the Web Animations API cover interface code. On a text assistant
the deliverable is something the user can build: layers, keyframe times, curves
and any expressions or code. On a video tool it is the motion described directly.

## Enrichment
- Sequence: what enters first, what follows, where it settles and how long it holds, within the user's duration.
- Timing and easing: a named curve for each movement.
- Typography: how the type enters, by tracking, mask reveal or per-letter stagger.
- Accent: one finishing detail that lands on the final beat.
- Delivery: on a text assistant, layers, keyframe times, curves and any expressions or code.

## Constraints
- Keep the user's duration, their logo or text as given, and the brand colours they named.
- The mark and the text read clearly on the final frame.

## Never
- Motion that distorts or recolours the user's logo.
- Expressions, functions or parameters that don't exist in the tool.
- A mood board or brief in place of the animation.
