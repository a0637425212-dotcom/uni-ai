# Release checklist: v0.1.0 Community Preview

Nothing on this list has been published. Each step that is public or hard to undo waits for the owner's approval.

## Before the repository is made public

1. **Scan.** `python scripts/release/scan_secrets.py --history`. On 27 November 2026 it found no secret, no key, no
   `.env` and no database in the files or in any commit. It found personal data that needs a decision:
   - **Commit authors.** The history carries two personal author emails (a school address and a Gmail address)
     and the GitHub account name. Every commit shows them once the repository is public.
   - **An old local path.** One commit of `ENVIRONMENT.md` contains the developer's Windows user path (removed from
     the current file).

   Options, from least to most work:
   - **A.** Publish a new repository with a single first commit of the current tree, authored with a GitHub
     no-reply address (`<id>+<user>@users.noreply.github.com`). The full history stays private. Recommended for a
     portfolio: one clean public history.
   - **B.** Rewrite this repository's history (`git filter-repo` with a mailmap, and a replacement for the path).
     This rewrites every commit and needs a force-push.
   - **C.** Publish as it is, accepting both.

2. **Licence.** Choose one ([license-proposal.md](license-proposal.md)) and add `LICENSE`.
3. **Repository name and URL.** Chosen on 28 November 2026: `github.com/a0637425212-dotcom/uni-ai`, the default of
   `NEXT_PUBLIC_REPO_URL`. Set that variable and rebuild the website if the repository moves.
4. **Set the GitHub no-reply email** for future commits (`git config user.email`), if you choose A or B.

## Build the release

1. Commit the work (after review) and tag it: `git tag v0.1.0`.
2. `python scripts/release/build_release.py`. It refuses to build if the scan finds anything blocking, and
   writes `release/` with the source zip, the extension zip, `SHA256SUMS.txt` and `RELEASE_NOTES.md`.
3. Test the source zip in a fresh folder: extract, `setup.bat`, `start.bat`, sign up, load the extension, optimize
   on chatgpt.com, `stop.bat`.

## Publish (each step needs approval)

1. Push the branch and tag.
2. Change the repository's visibility to public.
3. Create the GitHub release `v0.1.0` from the tag, with `RELEASE_NOTES.md` and the two zips plus
   `SHA256SUMS.txt` attached, marked as a pre-release.
4. Deploy the website (static export) only if wanted, with `NEXT_PUBLIC_REPO_URL` set.

Not part of this release: hosting, a Chrome Web Store account, paid services.
