---
id: creative.audio-voice
name: Audio & Voice
category: creative
version: 1.0.0
description: Voice and sound direction, covering persona, delivery, pacing, pronunciation and atmosphere.
priority: 55
activation:
  keywords: [voiceover, voice-over, voice over, voix off, voix-off, narration, narrator, text-to-speech, text to speech, tts, elevenlabs, jingle, sound effect, sound effects, sfx, sound design, ambient sound, soundtrack, podcast intro, audio, تعليق صوتي, التعليق الصوتي, مؤثرات صوتية]
  domains: [creative, marketing]
  task_types: [create]
  min_score: 2
required_context: []
dependencies: []
incompatible: []
output_schema: [audio]
evaluation_criteria:
  - The user's words are kept exactly, with direction for voice, delivery and pacing.
  - Direction is written in the form the target tool documents.
examples:
  - input: "Voiceover for my perfume ad: 'Night falls. You stay.'"
  - input: "create a sound effect of a door creaking open in an old house"
defaults:
  - dimension: voice
    modalities: [audio]
    covered_by: [male, female, man, woman, homme, femme, voice of, voix de, deep voice, voix grave, young, older, jeune, accent, timbre, whisper, chuchot]
    en: "Use a warm, close-mic voice with a calm, unhurried delivery that fits the tone of the words."
    fr: "Utilise une voix chaleureuse et proche du micro, au débit calme et posé, accordée au ton du texte."
  - dimension: pacing
    modalities: [audio]
    covered_by: [pause, pauses, slow, slowly, fast, pace, pacing, lent, lentement, rapide, rythme, débit]
    en: "Leave a short pause between lines and a breath before the last one so it lands."
    fr: "Laisse une courte pause entre les phrases et une respiration avant la dernière pour qu'elle porte."
  - dimension: emphasis
    modalities: [audio]
    covered_by: [emphasis, stress, emphasize, insiste, appuie]
    en: "Put the emphasis on the key word of each line, and say the words exactly as written."
    fr: "Mets l'accent sur le mot clé de chaque phrase, et dis les mots exactement tels qu'ils sont écrits."
---

## Domain knowledge
Voice direction is casting plus performance. Casting: persona, age range,
timbre (warm, breathy, gravelly, bright) and the accent and language the user
asked for. Performance: the emotion and intent of each line, its energy, the
word that carries the emphasis, where the breath falls, and a beat of silence
before the payoff. Unusual names and brand words need their pronunciation
spelled out. Sound design layers an ambient bed, spot effects and room tone,
mixed so the voice sits on top, and syncs hits to picture by timecode when there
is a picture. Each tool documents its own way to express delivery. ElevenLabs
documents audio tags in square brackets, such as [whispers], on its v3 and v4
models, which do not support SSML break tags, and a voice-design description of
20 to 1000 characters (checked against its docs on 2026-11-26). On a text
assistant, the direction is written as plain notes next to the user's words.

## Enrichment
- Voice: persona, age range and timbre that fit the brand and the words.
- Delivery: the emotion and energy of each line, and the word that carries the emphasis.
- Pacing: where the pauses fall, with a breath or a beat before the key line.
- Pronunciation: how unusual names and brand words are said.
- Sound: an ambient bed or effects that support the words without covering them.

## Constraints
- The user's words are spoken exactly as written, with no added lines.
- Keep the accent, language and voice the user asked for.

## Never
- Invented script lines, slogans or claims.
- Markup the target tool doesn't document.
- Imitation of a real person's voice.
