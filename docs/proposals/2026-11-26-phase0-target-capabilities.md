# Phase 0: target capabilities, checked against official docs

Date: 2026-11-26. Output file: `apps/api/app/engine/targets.json`. The engine does not load it yet.

## Method

- Six fetch agents read the vendors' own help centres and developer docs. They used no memory and no third-party sites, except Higgsfield's catalogue when it describes the models it hosts.
- Each field in `targets.json` has a `value`, a `basis`, the `source` URLs and `verified_on`.
- Basis values:
  - `page`: stated on the page.
  - `page_summary`: from a summary of a long page's unread part. Re-check before relying on it.
  - `examples`: inferred from the vendor's own example prompts.
  - `not_found`: looked for and absent.
  - `blocked`: the page refused the fetch.
- Unknown values stay `null`.
- Wording is paraphrased. Open the URL for the exact text.
- Not checked myself: I did not reread the pages after the agents. The verification rests on their reports.

## Result per target

| Target | Coverage | What is solid | What is missing |
|---|---|---|---|
| ChatGPT | 10 page, 1 not found | Images and editing on all tiers, any aspect ratio. Web search with citations. Python runs inside code blocks. No video: Sora was discontinued. | Audio files (voice is conversation only). No "Canvas" side panel was found in the docs. |
| Claude | 8 page, 1 not found | No photos or illustrations, but SVG/HTML diagrams are possible. Artifacts. Web search with citations. XML tags recommended. | Audio generation. |
| Gemini app | 11 page | Nano Banana images, editing, multi-image. Video is **Gemini Omni**, not Veo: 3 to 10 s (15 s on Ultra), with audio, paid plan. Canvas. | Exact aspect-ratio list in the app. Citations appear only sometimes. |
| Nano Banana | 9 page, 1 not found | Five model IDs. Up to 14 references. 1K/2K/4K. Text rendering. Narrative prompting guidance. | Full aspect-ratio list (only part of the page was read). No negative-prompt parameter found. |
| Midjourney | **9 blocked** | Nothing. | The docs site returned HTTP 403 to the fetcher. All parameters (`--ar`, `--no`, `--stylize`…) are unverified. |
| Higgsfield | 8 page, 2 not found | A platform hosting Seedance, Kling, Wan, MiniMax, MAGI-2 and others, with per-model durations. About 80 named camera presets. A public API exists. | How a preset is applied (tag or picker). Prompt guidance (the Academy was not read). API parameters. |
| Kling | 10 page, 2 examples, 3 not found | 3.0: T2V, I2V, first/last frame, element references, 3 to 15 s, 720p/1080p, native audio in 5 languages, multi-shot. | Aspect ratios, negative prompt and camera parameters: the API reference did not render as text. No 4.0 spec page. |
| Veo | 6 page, 4 summary, 3 not found | Gemini API Veo was **shut down**; Veo 3.1 lives on Vertex/Agent Platform. Prompt-guide elements. `negativePrompt` exists (summary). | Durations and ratios come from a summary. Image-to-video, first/last frame and the audio parameter were not read. |
| Seedance | 8 page, 2 examples, 5 not found | 2.5: up to 30 s, two extensions, up to 30 image + 10 video + 10 audio references via `@Image 1`, joint audio, multi-shot, timestamped segments. | Ratios, resolutions, plain I2V. **`--ratio`/`--duration`/`--camerafixed` were not found**: the BytePlus API page did not render. The API is "coming soon". |
| ElevenLabs | 12 page | Models and languages (French: yes). `[tag]` audio tags on v3/v4. `<break>` works up to 3 s, but **not on v3/v4**. Voice-design length 20 to 1000 characters. Sound effects 0.1 to 30 s. | Numeric ranges for stability and style. The voice-design and speech-to-speech pages returned 403. |
| Perplexity | 10 page, 1 not found | Every answer cites sources. Images on all plans. Video on paid plans only, up to 8 s, first frame from an image. | Image aspect ratios. Date and domain filters are **API only**, not typed in the app. |
| Grok | 13 page, 2 not found | From the API docs: image generation and editing, video 1 to 15 s with 9 ratios and native audio, web and X search with citations. | Consumer app features: grok.com showed only a sign-in page. |

## Where the current engine disagrees with the docs

- **`adapters.py` ChatGPT `code_canvas="canvas"`.** The docs describe inline code blocks that run Python and preview HTML/React/SVG. They don't describe a side panel named Canvas. Phase 4 should say "a code block" or drop the claim.
- **`adapters.py` Perplexity note** ("ask for… a date range"). Date filters exist only in the API. In a pasted prompt, a date range is plain text the model may follow, not a control. Keep the wording neutral.
- **Video for Gemini users means Omni, not Veo.** A `veo` target has to mean Vertex Veo. A user of the Gemini app should get the Omni rules: 3 to 15 s, 16:9 or 9:16, no negative parameter, exclusions written in the prompt.
- **Seedance and Midjourney inline parameters must not be emitted yet.** No verified syntax exists. The proposal's `target_syntax` format stays off for both until it does.
- **Grok `creates_images=True`** is confirmed through the API docs, not the app.
- **ElevenLabs.** The compiler must not put SSML `<break>` in a v3/v4 script. Plain stage directions get read aloud, so delivery goes in `[tags]`.

## Blockers before phase 4 (targets)

1. **Midjourney:** fetching is blocked. Two ways forward: read docs.midjourney.com in the in-app browser (a real browser may pass the 403), or you paste the parameter-list page. Until then Midjourney stays all `null`.
2. **Kling and Seedance API references** are JavaScript pages that rendered empty. The browser can read them the same way.
3. **Veo naming:** keep `veo` (Vertex), add a Gemini Omni profile, or fold both into the Gemini target. This is your call.

Phases 1 to 3 (validator, compiler, skills) don't depend on these blockers.

## Still open from the proposal

1. Targets in v1: all 12, or a first set? Suggested: the 6 with solid coverage (ChatGPT, Claude, Gemini, Nano Banana, ElevenLabs, Perplexity), then Kling, Grok and Higgsfield. Midjourney, Seedance and Veo come once the blockers are cleared.
2. Limitation note: UI warning only, or also a line in the prompt?
3. Darija freeze: OK?
4. Manual scoring for the image, video and audio A/B tests: OK?
