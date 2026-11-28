# Changelog

## 0.1.0 Community Preview (unreleased, 27 November 2026)

First public, local-first release. UNI.AI runs on your computer; there is no hosted service. Licensed under MIT.

### Product

- Chrome extension (Manifest V3) for chatgpt.com and claude.ai: in-page UNI button and panel, floating fallback
  button, popup, side panel with Optimize, History and Settings, Apply to the prompt box (never sends), pairing.
- UNI Engine: Quick, Deep and Auto modes; 25 skills; intent analysis that keeps the user's action and
  deliverable; Creative Intelligence with 12 target profiles; Data Intelligence for DAX, Power BI and SQL;
  validation with visible checks; model router for NVIDIA's catalogue; Anthropic adapter; labelled local fallback.
- Dashboard: Overview, Prompt Studio, History, Skills, MCP Hub, Devices, Subscriptions tracker, Settings with
  JSON export and account deletion.
- Website: desktop-first product page with a three.js hero scene, privacy page.

### Local install

- `setup.bat`, `start.bat`, `stop.bat`, `status.bat`, `configure-ai.bat`, `reset-password.bat` (Windows).
- `UNI_ENV=local`: the API refuses non-loopback addresses outside production, prints email links to its log
  instead of sending them, and reads its secrets from Windows Credential Manager.
- Local engine by default, no key needed. Optional own key for NVIDIA or Anthropic; paid fallback off.
- The dashboard's local build hides email confirmation and explains the local password reset.

### Fixes

- An image or video request that mentions a website stays a media request instead of becoming a coding request
  (English and French tests).
- Website: the WebGL check no longer runs during hydration (it caused variable Total Blocking Time).
