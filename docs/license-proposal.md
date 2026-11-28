# Licence proposal (for the owner's decision)

> **Decided on 28 November 2026: MIT.** The text is in [LICENSE](../LICENSE). This page is kept as the record of
> the comparison.

No licence file has been added. Without one, a public repository is "all rights reserved": people can read the
code on GitHub but have no right to use, copy or modify it. This page compares the options for a free, local-first
portfolio project and recommends one. **Nothing changes until you choose.**

## Recommendation: Apache License 2.0

| | Apache-2.0 (recommended) | MIT | All rights reserved (no licence) |
|---|---|---|---|
| Others may use, modify, redistribute | yes | yes | no |
| Commercial use by others | yes | yes | no |
| Explicit patent grant from contributors | **yes** | no | n/a |
| Says the licence grants **no right to your name or brand** ("UNI.AI") | **yes** (section 6) | no | n/a |
| Contributors must mark changed files | yes | no | n/a |
| Length / familiarity | longer, very common in AI and data tooling | shortest, most common | |
| Fits a portfolio that recruiters and engineers can try | yes | yes | weaker: "look, don't touch" |

Why Apache-2.0 here: it is permissive (anyone can run and learn from UNI.AI, which is the point of a community
preview), it is the usual choice in the AI and data ecosystem, its patent grant protects users and contributors,
and section 6 keeps the UNI.AI name and wordmark yours even though the code is open. MIT is a fine, simpler
alternative if the brand protection doesn't matter to you.

If you want to keep the option of a commercial hosted product later: both licences allow that (you own the
copyright and can build closed features on top), but code already released under them stays usable by others.
If you'd rather not allow reuse at all, keep it unlicensed and say "source available for review" in the README.

## Compatibility with the dependencies

Checked from [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) (generated from the lock files on 27 November 2026):

- Almost everything is MIT, Apache-2.0, BSD, ISC or similar: compatible with either licence.
- `sharp` / `libvips` binaries (`@img/*`, pulled in by Next.js for image optimisation) are LGPL-3.0-or-later.
  They are downloaded by `npm ci` at setup, not copied into UNI.AI's release zip, and used unmodified: no
  obligation on UNI.AI's own licence.
- `certifi` (Python) is MPL-2.0 (file-level copyleft, used unmodified): no effect on UNI.AI's licence.
- `caniuse-lite` data is CC-BY-4.0 (attribution, given in the notices file).
- Fonts are SIL OFL 1.1 and brand icons CC0, credited in the website footer and the notices file.

## To apply the recommendation (after your approval)

1. Add `LICENSE` with the Apache-2.0 text and `NOTICE` with "UNI.AI, copyright 2026 <the name you want public>".
2. Change the README's Licence section and add `"license": "Apache-2.0"` to the `package.json` files and
   `license = "Apache-2.0"` to `apps/api/pyproject.toml`.
3. Decide which name appears in the copyright line: it becomes public.
