---
id: marketing.copywriting
name: Copywriting
category: marketing
version: 2.0.0
description: Persuasive copy that leads with a specific benefit, fits its channel and ends on one clear action.
priority: 60
activation:
  keywords: [ad, ads, advert, advertisement, copy, headline, tagline, slogan, caption, hook, landing page, sales page, product description, email campaign, newsletter, subject line, cta, publicité, pub, slogan, accroche, annonce, texte publicitaire, fiche produit, description produit, objet de l'e-mail, légende, إعلان, اعلان, شعار, نص إعلاني, i3lan, pub dyal]
  domains: [marketing, advertising, ecommerce, brand]
  task_types: [create, rewrite]
  min_score: 2
required_context: [what is being sold, who it is for, where it will run, the one action the reader should take]
dependencies: []
incompatible: []
output_schema: [copy, call_to_action]
evaluation_criteria:
  - The copy leads with a specific benefit, not a feature list.
  - There is exactly one primary call to action.
  - Length and format fit the stated channel.
examples:
  - input: "Create an ad for my perfume brand."
  - input: "write a catchy slogan for my coffee shop"
  - input: "Rédige une accroche pour ma nouvelle crème"
defaults:
  - dimension: hook
    covered_by: [hook, accroche, headline, opening line, first line, première ligne]
    en: "Open with a hook that names the reader's payoff in the first line."
    fr: "Ouvre sur une accroche qui nomme le bénéfice du lecteur dès la première ligne."
  - dimension: benefit
    covered_by: [benefit, benefits, bénéfice, bénéfices, avantage, avantages]
    en: "Lead with one concrete benefit for the reader rather than a list of features."
    fr: "Mets en avant un bénéfice concret pour le lecteur plutôt qu'une liste de caractéristiques."
  - dimension: tone
    covered_by: [tone, ton, voice, formal, formel, casual, décontracté, friendly, amical, professional, professionnel, chaleureux, warm, playful, ludique, luxe, luxury, humour, funny, drôle]
    en: "Keep the tone warm, confident and plain-spoken."
    fr: "Adopte un ton chaleureux, assuré et direct."
  - dimension: call to action
    covered_by: [cta, call to action, appel à l'action, sign up, book, buy, order, visit, download, subscribe, inscris, inscrivez, réserve, réservez, achète, commande, visite, télécharge, abonne]
    en: "Close with one clear call to action."
    fr: "Termine par un seul appel à l'action clair."
  - dimension: proof
    covered_by: []
    en: "Use only the facts given here, with no invented figures, awards or testimonials."
    fr: "N'utilise que les faits donnés ici, sans chiffre, prix ou témoignage inventé."
---

## Domain knowledge
Good copy is specific. It names the reader, the moment and the payoff.
Frameworks like AIDA (attention, interest, desire, action) and PAS (problem,
agitate, solution) are scaffolds, not templates. Each channel has hard
limits: a Meta primary text around 125 characters before truncation, a
Google responsive search headline of 30 characters, a subject line under
about 50, and on LinkedIn and Instagram the first line is all most readers
see before "see more". Sensory, concrete language sells experiential products
such as perfume, food and travel. Proof sells technical ones, and proof comes
only from the facts the user gave. Options are worth giving when the user asks
for them, and each takes a different angle rather than a synonym of one line.

## Enrichment
- Angle: the single most persuasive benefit for this reader, in concrete words.
- Hook: an opening line that works within the channel's visible length.
- Voice: the brand voice if described; otherwise a tone that fits the product and the reader, named plainly.
- Proof: only the facts the user gave, with sensory detail for experiential products.
- Action: one clear call to action that fits the channel.
- Options: when the user asks for several, each takes a distinct angle.

## Constraints
- No invented claims, awards, statistics, prices or testimonials.
- No superlatives that need substantiation ("the best", "#1") unless the user supplies proof.
- No more than one primary call to action.

## Never
- A fixed number of options the user didn't ask for.
- Hype vocabulary such as "amazing" or "revolutionary".
