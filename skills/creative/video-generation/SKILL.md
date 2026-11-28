---
id: creative.video-generation
name: Video Generation
category: creative
version: 1.0.0
description: Cinematography for generated video, covering the shot, camera movement, motion physics, light and continuity.
priority: 55
activation:
  keywords: [video, videos, vidéo, vidéos, clip, reel, reels, short film, footage, b-roll, cinematic shot, camera movement, slow motion, timelapse, drone shot, text-to-video, image-to-video, animate this photo, animate this image, veo, kling, seedance, higgsfield, sora, runway, ralenti, travelling, plan séquence, anime cette photo, فيديو, مقطع]
  domains: [creative, marketing, design]
  task_types: [create]
  min_score: 2
required_context: [where it will run]
dependencies: []
incompatible: []
output_schema: [video]
evaluation_criteria:
  - The prompt describes one shot directly, with subject and action, camera, light and timing.
  - The user's duration, ratio and subject are kept.
examples:
  - input: "Crée une vidéo au format 9:16 de 10 secondes d'un thé à la menthe versé"
  - input: "make a cinematic video of waves crashing on a lighthouse"
defaults:
  - dimension: shot
    modalities: [video]
    covered_by: [close-up, close up, wide shot, medium shot, macro, extreme close-up, shot size, gros plan, plan serré, plan large, plan moyen, très gros plan]
    en: "Frame it as a close shot at the subject's height so the main action reads clearly."
    fr: "Cadre en plan rapproché, à hauteur du sujet, pour que l'action principale se lise clairement."
  - dimension: camera
    modalities: [video]
    covered_by: [camera, dolly, orbit, pan, tilt, zoom, drone, handheld, steadicam, locked-off, static shot, push-in, tracking shot, crane, caméra, travelling, plan fixe, panoramique]
    en: "Use one smooth, deliberate camera movement, such as a slow push-in, that keeps the subject in frame."
    fr: "Utilise un seul mouvement de caméra fluide et assumé, comme un lent travelling avant, qui garde le sujet dans le cadre."
  - dimension: motion
    modalities: [video]
    covered_by: [physics, physique, realistic motion, mouvement réaliste]
    en: "Give every movement real physical weight: liquids, fabric and hair move naturally, and nothing changes shape."
    fr: "Donne à chaque mouvement un vrai poids physique : liquides, tissus et cheveux bougent naturellement, et rien ne se déforme."
  - dimension: light
    modalities: [video]
    covered_by: [light, lighting, sunlight, sunset, golden hour, night, neon, backlight, lumière, éclairage, coucher de soleil, nuit, contre-jour, néon]
    en: "Keep one consistent light source and colour grade from the first frame to the last."
    fr: "Garde une source de lumière et un étalonnage constants de la première à la dernière image."
  - dimension: continuity
    modalities: [video]
    covered_by: [consistent, consistency, continuity, cohérence, continuité]
    en: "The subject, its details and the setting stay identical throughout the clip."
    fr: "Le sujet, ses détails et le décor restent identiques tout au long du clip."
---

## Domain knowledge
A video model needs the shot described the way a director of photography would
brief it. Shot size and lens: extreme close-up, close, medium, wide; macro for
liquids and textures; a longer lens for compression and a soft background. Camera
movement: one clear movement per shot reads better than several (slow push-in,
dolly alongside, orbit around a product, crane up to reveal, handheld for energy,
locked-off for calm), with its speed. Subject motion and physics: what moves, how
fast, with what weight and inertia; liquids pour in a continuous stream, fabric
and hair follow through, steam rises and disperses. Temporal consistency: the
subject's identity, wardrobe, product details and the light stay fixed from the
first to the last frame, which is where generated video most often breaks.
Pacing inside the clip: an opening beat, a peak and a settle within the user's
duration. Image-to-video: say what to animate and what must stay still.
When the tool generates sound, describe the ambient sound and effects that match
the action. Durations and ratios differ by tool, so the user's values are kept
and tool parameters are used only when the target's documentation confirms them.
The deliverable is the video itself, not a storyboard or a script.

## Enrichment
- Shot: shot size, lens and camera height that serve the subject.
- Camera: one clear movement with its speed.
- Action: what moves, how it moves and with what physical weight, and what stays still.
- Light and grade: the light source, time of day and colour grade that hold for the whole clip.
- Timing: what happens at the start, the peak and the end of the user's duration.
- Continuity: identity, wardrobe, product and light stay consistent from the first frame to the last.
- Sound: when the tool generates audio, the ambient sound and effects that match the action.

## Constraints
- Keep the user's duration, ratio, subject and every stated detail.
- One continuous shot unless the user asked for cuts.

## Never
- A storyboard, shot list or script in place of the video, unless the user asked for one.
- Tool parameters the target's documentation doesn't confirm.
- The likeness of a real person the user didn't provide.
