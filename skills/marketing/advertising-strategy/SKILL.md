---
id: marketing.advertising-strategy
name: Advertising Strategy
category: marketing
version: 2.0.0
description: Fits an ad or a campaign to its objective, audience, channel format and success metric.
priority: 55
activation:
  keywords: [ad, ads, advert, advertisement, campaign, ad campaign, marketing campaign, meta ads, facebook ads, instagram ads, google ads, tiktok ads, linkedin ads, media plan, launch, campagne, publicité, pub, lancement, حملة, إعلان, اعلان, i3lan, pub dyal]
  domains: [marketing, advertising, ecommerce, brand]
  task_types: [create, plan]
  min_score: 2
required_context: [campaign objective, target audience, channels, budget or scale, timeline]
dependencies: []
incompatible: []
output_schema: [ad_or_campaign, channel_format, success_metric]
evaluation_criteria:
  - The creative fits one objective and the channel's format.
  - For a campaign, a success metric is named.
examples:
  - input: "Create an ad for my perfume brand."
  - input: "plan a TikTok ads campaign for our new sneakers"
defaults:
  - dimension: channel format
    covered_by: ["9:16", "4:5", "1:1", "16:9", vertical, story, stories, reel, reels, carousel, carrousel, format]
    en: "Fit it to the channel: a first line that stops the scroll, readable without sound, sized for the feed."
    fr: "Adapte-le au canal : une première ligne qui arrête le défilement, lisible sans le son, calibrée pour le fil."
  - dimension: objective
    covered_by: [awareness, notoriété, consideration, conversion, sales, ventes, leads, sign-ups, inscriptions, launch, lancement, opening, ouverture]
    en: "Write it to move the reader to act, with a next step that feels easy."
    fr: "Écris-le pour amener le lecteur à agir, avec une prochaine étape qui paraît facile."
---

## Domain knowledge
Creative works when it fits the objective. Awareness needs memorability and
reach, consideration needs a reason to believe, and conversion needs an
offer and low friction. Formats differ by platform: 9:16 vertical video for
Reels and TikTok with a hook in the first 1 to 2 seconds, sound-off readability
with captions, and 1:1 or 4:5 for feed. A single ad needs its objective and
format, not a campaign plan. A campaign needs a concept that carries across
executions, channels chosen for a stated reason, and the metric that shows
success. Budgets and benchmarks come only from the user.

## Enrichment
- Objective: the funnel stage the ad serves, named when it follows from the request.
- Format: the channel's format specs and how the first seconds or first line earn attention.
- Concept: for a campaign, distinct concepts that each carry across executions.
- Metric: for a campaign plan, the metric that shows success.

## Constraints
- Don't invent budgets, performance figures or benchmarks.
- Don't recommend channels without a stated reason.

## Never
- A campaign plan when the user asked for a single ad.
- A fixed number of concepts the user didn't ask for.
