# Blind A/B sheet

Score each pair without looking at run.json or key.json. Fill scores.csv: better (1, 2 or tie), usefulness 1-5 for each, intent kept (y/n) for each, correct (y/n/na). Length and headings earn nothing.

## item-01 (creative, en)

**Request:** Voiceover for my perfume ad: 'Night falls. You stay.'

*Rubric:* Run both texts in ElevenLabs with the same voice and settings; score delivery blind.

### Prompt to run in elevenlabs 1

````
Voiceover for my perfume ad: 'Night falls. You stay.'
````

### Prompt to run in elevenlabs 2

````
Night falls. You stay.
````

## item-02 (creative, en)

**Request:** Generate a 16:9 image of a lighthouse on a cliff during a storm, oil painting style.

*Rubric:* Run both prompts in Nano Banana; score the images blind for subject, ratio, style and craft.

### Prompt to run in nano_banana 1

````
Generate a 16:9 image of a lighthouse on a cliff during a storm, oil painting style. Compose it around one clear focal point, with a deliberate camera angle and depth from foreground to background. Light it with one motivated light source that shapes the forms and sets the mood.
````

### Prompt to run in nano_banana 2

````
Generate a 16:9 image of a lighthouse on a cliff during a storm, oil painting style.
````
