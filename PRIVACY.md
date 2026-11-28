# Privacy: UNI.AI v0.1.0 Community Preview

UNI.AI runs on your own computer. The UNI.AI project operates no server: it receives none of your prompts,
accounts, settings or usage. This page describes what the software on your computer reads, stores and sends.
The same text, shorter, is on the website's privacy page.

## What the extension reads

- **Only the prompt box**, and only when you click UNI (or Optimize in the side panel), after you agree to a
  one-time notice. It never reads the conversation, other tabs or your browsing.
- It **never presses Send**, never asks for your ChatGPT or Claude password, and never reads or uses their cookies.
- Chrome permissions: `storage`, `sidePanel`, access to `chatgpt.com` and `claude.ai` (for the button), and to
  `http://localhost:8000` (the UNI API on your computer).

## What is stored, and where

| Data | Where | Removed by |
|---|---|---|
| Extension settings, local history | Chrome storage on this device | the side panel's Clear buttons, or removing the extension |
| Your local account: email, password hash (Argon2id), settings, paired devices | `apps\api\uni.db` (SQLite) in the UNI.AI folder | dashboard Settings, Delete account; or deleting the file |
| Activity records: platform, mode, skills, score, timing, **without the prompt text** (if activity tracking is on) | the same database | turning tracking off, or deleting the account |
| Prompt text and results | the same database, **only** if you turn on history sync and save | turning history sync off deletes the synced history |
| Sign-in secret, MCP token key, your own provider key | Windows Credential Manager, entries `uni-ai` | deleting those entries |
| Logs (requests, errors; never keys or passwords) | the `logs` folder | deleting the files |

The email address is used to sign in. No email is ever sent by the Community Preview.

## What leaves your computer

| Engine | Your prompt goes to |
|---|---|
| Local engine (the default) | nowhere |
| NVIDIA API catalogue, with your key | NVIDIA, when you click Optimize, under NVIDIA's terms and privacy policy |
| Anthropic Claude, with your key | Anthropic, when you click Optimize, under Anthropic's terms and privacy policy |

Paid providers are never used as a fallback. If the provider fails, the local engine answers, on your computer.

The MCP Hub contacts only the MCP servers you add, with the token you give it.

Your prompt also reaches ChatGPT or Claude when **you** press Send there, as it would without UNI.AI.

## The website

The project website is a static page with no cookies, no analytics and no forms. Its links go to GitHub.

## Export and deletion

Dashboard **Settings** exports everything about your account as JSON and deletes the account with all its rows.
Uninstalling (see [docs/install.md](docs/install.md)) removes the rest.

## Changes

This page describes the software as built for v0.1.0 (27 November 2026). It changes when the software changes.
