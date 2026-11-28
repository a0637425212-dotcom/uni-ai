---
id: creative.image-generation
name: Image Generation
category: creative
version: 2.0.0
description: Art direction for images, covering subject, composition, light, lens, materials, palette and medium.
priority: 55
activation:
  keywords: [image, images, picture, photo, photography, photograph, photoshoot, illustration, illustrated, render, 3d render, midjourney, dall-e, dalle, stable diffusion, flux, nano banana, generate an image, poster, wallpaper, packshot, product shot, product photo, key visual, thumbnail, oil painting, watercolor, watercolour, painting, image générée, affiche, illustrée, visuel, peinture, aquarelle, dessin, صورة, رسم, ملصق, تصويرة, tswira]
  domains: [design, creative, marketing]
  task_types: [create]
  min_score: 2
required_context: [where it will run]
dependencies: []
incompatible: [development.debugging]
output_schema: [image]
evaluation_criteria:
  - The prompt describes the image directly, with subject, composition, light, palette and medium.
  - Every detail the user gave is kept, including the ratio and style.
examples:
  - input: "generate an image of a perfume bottle on marble"
  - input: "Crée une affiche illustrée pour un concert de jazz"
defaults:
  - dimension: composition
    modalities: [image]
    covered_by: [composition, framing, close-up, close up, wide shot, angle, top view, overhead, flat lay, centered, rule of thirds, low angle, high angle, cadrage, gros plan, plan serré, plan large, vue de dessus, plongée, contre-plongée]
    en: "Compose it around one clear focal point, with a deliberate camera angle and depth from foreground to background."
    fr: "Compose l'image autour d'un point focal net, avec un angle de vue assumé et de la profondeur du premier plan à l'arrière-plan."
  - dimension: light
    modalities: [image]
    covered_by: [light, lighting, lit, sunlight, sunset, sunrise, golden hour, blue hour, neon, backlight, backlit, rim light, studio light, lumière, éclairage, éclairé, coucher de soleil, lever de soleil, contre-jour, heure dorée, néon]
    en: "Light it with one motivated light source that shapes the forms and sets the mood."
    fr: "Éclaire la scène avec une source de lumière motivée qui sculpte les volumes et installe l'ambiance."
  - dimension: palette
    modalities: [image]
    covered_by: [palette, colour, color, colours, colors, tones, monochrome, black and white, pastel, couleur, couleurs, tons, teintes, noir et blanc]
    en: "Keep the palette restrained and tied to the mood, with one accent colour that draws the eye."
    fr: "Garde une palette resserrée, accordée à l'ambiance, avec une seule couleur d'accent qui attire le regard."
  - dimension: materials
    modalities: [image]
    covered_by: [texture, textures, material, materials, brushwork, impasto, grain, glossy, matte, matière, matières, mat, brillant]
    en: "Render the materials precisely: surface texture, reflections and fine detail where the eye lands."
    fr: "Rends les matières avec précision : texture des surfaces, reflets et détails fins là où le regard se pose."
---

## Domain knowledge
An image model responds to concrete visual description, not to instructions
about quality. Art direction decides, in order: the subject and its specific
details (material, age, wear, expression); the composition (framing, camera
angle, rule of thirds, leading lines, foreground, midground and background,
negative space reserved for a headline); the light (key, fill and rim, golden
hour backlight, overcast softness, hard noon, volumetric shafts, practical
lights, neon); the lens look and depth of field (wide environmental, natural
50mm, 85mm portrait compression, macro, shallow focus); the materials (glass
refraction and caustics, brushed metal highlights, fabric weave, skin with
subsurface glow); the palette (a limited palette with one accent, brand colours
when given); and the medium and style (oil, watercolour, gouache, screen print,
3D render, film photography; style is an era or movement, medium is the
material). Product and advertising photography adds a hero angle, controlled
reflections, a legible label and clean space for copy. Text inside images is
still unreliable on many models, so on-image text stays short and quoted.
The deliverable is the image itself. A prompt for another tool is written only
when the user asks for one. Tool-specific parameters are used only when the
target's documentation confirms them.

## Enrichment
- Subject: the user's subject with the concrete details that make it specific.
- Composition: framing and camera angle that serve the subject, with space kept for text when the image carries a headline.
- Light: a named light setup and time of day that fit the mood.
- Lens and depth: the lens look and depth of field a photographer would choose for this shot.
- Palette: a restrained palette tied to the mood or the brand, with one accent.
- Medium and style: the user's style kept; when it is open, one medium that suits the subject.
- Format: the user's ratio kept; when it is open, the ratio of the intended use (4:5 feed, 9:16 story, 16:9 banner).

## Constraints
- Keep the user's subject, style, ratio and every stated detail.
- Text in the image: only the words the user gave, in quotes, kept short.

## Never
- A request to write a prompt, unless the user asked for one.
- Quality filler such as "masterpiece", "8k", "ultra-detailed" or "trending".
- A living artist's signature style, trademarked characters, or a real private person.
