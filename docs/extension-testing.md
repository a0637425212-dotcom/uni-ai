# Testing the Chrome extension

The extension is not on the Chrome Web Store yet. Load it unpacked.

## Build and load

```powershell
npm run build -w @uni/extension
```

1. Open `chrome://extensions` and turn on **Developer mode**.
2. Click **Load unpacked** and pick `apps/extension/dist`.
3. Pin UNI.AI. `Alt+U` opens the popup.

### After every rebuild

Chrome does not pick up a rebuilt `dist` by itself, and it never re-injects the content script into tabs that are already open:

1. `chrome://extensions` → UNI.AI → the circular **Reload** arrow (or **Remove** and **Load unpacked** again if the ID changed).
2. Reload every chatgpt.com / claude.ai tab (`Ctrl+R`). Until you do, those tabs run the old copy, or none.

The extension calls the API at `http://localhost:8000` by default (side panel → Settings → API). Builds made before 2026-11-26 defaulted to "Production" (`https://api.uni-ai.site`, not deployed yet) and saved that choice the first time any setting changed; if requests fail with "Can't reach the UNI API at https://api.uni-ai.site", pick **Local development** in Settings → API and pair again. A build for the store opts into production with `VITE_UNI_API_TARGET=production`. The API must allow the extension's origin: copy its ID from `chrome://extensions` and set:

```powershell
$env:UNI_EXTENSION_ORIGINS='["chrome-extension://<your-extension-id>"]'
```

## Manual checks

| Check | Expected |
|---|---|
| Open chatgpt.com or claude.ai | The UNI button appears just above the prompt box's top-right corner (below it when there is no room) and follows the box |
| The prompt box is missing or off screen for over a second | A small "UNI" button floats bottom-right instead. Drag it anywhere, or focus it and press Alt+arrow keys; the spot is remembered per site. Click opens the same panel |
| Sign-in pages and "verify you are human" checks | No button |
| Type a prompt, click UNI | The panel opens. The first time, it explains what is read and sent; "I understand, continue" accepts |
| Optimize | Before/after, activated skills, score, questions; a label says whether the AI engine or the local engine ran |
| "Apply to chat box" | Replaces the text in the prompt box. **Nothing is sent**: you press Send yourself |
| Copy | Copies the optimized prompt |
| Side panel → History | Lists local history; search, favourite, clear |
| Dashboard → Devices → Create pairing code, then side panel → Settings → Pair | Extension shows the account; Devices lists "Chrome extension"; reusing the code fails |
| Revoke the extension in Devices | Its next request signs it out |
| Turn off "Show UNI button on supported sites" | Button disappears; the side panel still works |

## If the button doesn't appear

The content script writes what it sees onto its host element. On the chat page open DevTools (`F12`) → Console and run:

```js
document.getElementById("uni-ai-host")?.dataset
```

| Result | Meaning |
|---|---|
| `undefined` | The content script isn't running in this tab: reload the extension, then the tab. Check `chrome://extensions` for errors and that the site is allowed (Details → Site access) |
| `uniState: "inline"` | Button shown next to the box named in `uniComposer` |
| `uniState: "floating"` | No usable prompt box on screen; the floating button is shown. Send `uniComposer` and a screenshot if a box is visible |
| `uniState: "hidden"` | Sign-in page, bot check, or "Show UNI button" is off in Settings |
| `uniState: "searching"` | Under a second after load; check again |

The console also logs `[UNI.AI] content script 0.1.0 active on <site>` once per page load.

How detection works (`apps/extension/src/content/adapters/detect.ts`): the platform's known selectors are tried first, but an element only counts if it is editable and visible (not hidden, not zero-size, not inside `hidden`, `aria-hidden` or `inert`). If none match, any visible editable box labelled like a chat box ("Ask…", "Message…", "Reply…", "How can I help…") is used. The search re-runs on DOM changes, resize, scroll, focus, SPA navigation and every second; if the page removes the UNI element it is put back.

## Automated coverage

Detection, placement and the read/write helpers are unit-tested with jsdom and a faked layout in `apps/extension/src/content/adapters/adapters.test.ts` and `apps/extension/src/content/placement.test.ts` (`npm test`).

There is no live test in CI. On 2026-11-26 the built extension was run by hand-written Playwright script in a real Chromium against live chatgpt.com, **signed out** (results in TASKS.md). Signed-in ChatGPT and the claude.ai composer still need a check in your own browser: claude.ai showed the test browser a Cloudflare check, and the script doesn't sign in or complete bot checks.
