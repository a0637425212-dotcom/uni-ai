# Troubleshooting

Start with **`status.bat`**: it says whether UNI.AI is running, which engine is configured and which secrets
exist (never their values). Logs are in the `logs` folder: `setup.log`, `api.log` / `api.err.log`,
`dashboard.log` / `dashboard.err.log`.

## Setup

| You see | Do this |
|---|---|
| `Node.js was not found` or `too old` | Install the LTS version from https://nodejs.org (20.19 or newer), open a **new** window, run `setup.bat` again. |
| `uv ... was not found` | `winget install --id=astral-sh.uv -e` (or the installer on docs.astral.sh), open a new window, run `setup.bat` again. |
| "Windows protected your PC" | The zip has the downloaded-from-internet mark: right-click the zip, **Properties**, **Unblock**, extract again. Or click **More info**, **Run anyway**, once you have checked where the zip came from. |
| `npm ci failed` | Usually the network or an antivirus locking files. Check the end of `logs\setup.log`, then run `setup.bat` again. In a OneDrive folder, move UNI.AI out of it. |
| `uv sync failed` | uv needs to download Python 3.12 the first time: check the network or proxy. `uv python install 3.12` shows the real error. |
| `Dashboard build failed` with a font error | The build downloads the Instrument Serif font once: it needs internet. Run `setup.bat` again when online. |
| `UNI.AI is running. Run stop.bat first` | Setup can't replace files in use: `stop.bat`, then `setup.bat`. |

## Start

| You see | Do this |
|---|---|
| `Setup hasn't finished` | Run `setup.bat` (again) until it ends with "Setup finished". |
| `Port 8000 (or 3001) is already used by ...` | Another program uses the port. If it is an older UNI.AI, run `stop.bat`. Otherwise close that program, or for the dashboard set `UNI_DASHBOARD_PORT`. |
| `The API did not start` | Read `logs\api.err.log`. `Refusing to listen on ...` means `UNI_HOST` was set to a network address: remove it. A database error after an update: run `setup.bat` (it applies the migrations). |
| `The dashboard did not start` | Read `logs\dashboard.err.log`. If it mentions a missing build, run `setup.bat`. |
| The browser shows "This site can't be reached" | UNI.AI isn't running (run `start.bat`), or you typed `https://`: the address is **http**://localhost:3001. |

## Dashboard and account

| You see | Do this |
|---|---|
| Forgot your password | `reset-password.bat`, then sign in again. There is no email in the local version. |
| "Request blocked" when saving | Open the dashboard as `http://localhost:3001` (the address start.bat opens), not through another host name. |
| A verification or reset email is mentioned | The local version prints such links to `logs\api.err.log` instead of sending them; you don't need them. |

## Extension

| You see | Do this |
|---|---|
| No UNI button on ChatGPT or Claude | Reload the tab after loading the extension. Check that UNI.AI is on in `chrome://extensions`. Click the UNI.AI icon: the popup says whether it found the prompt box. If not, use the side panel's **Manual** tab. |
| "Can't reach the UNI API at http://localhost:8000" | UNI.AI isn't running: `start.bat`. Then **Try again**. |
| "Can't reach the UNI API at https://api.uni-ai.site" | The extension's **Settings, API** is set to Hosted, which doesn't exist yet: choose **This computer**. |
| Pairing code refused | Codes work once, for 10 minutes: create a new one in **Devices**. After `reset-password.bat` every device is signed out: pair again. |
| "Couldn't insert the prompt automatically" | The site changed its prompt box. The result is already copied: paste it. |
| claude.ai shows "Verify you are human" | That is the site's own check, not UNI.AI. Complete it yourself. UNI.AI never answers it for you. |

## Engine

| You see | Do this |
|---|---|
| Results are labelled **Local engine** although you added a key | Run `status.bat`: the engine and key must both be set. Restart after `configure-ai.bat`. If the provider failed or was too slow, that run fell back to the local engine on purpose; `logs\api.err.log` says why (for example `auth` for a wrong key, `rate_limited`). |
| NVIDIA answers slowly or `rate_limited` | The free developer access has limits NVIDIA sets. Use Quick mode, wait, or switch to the local engine. |
| Anthropic `auth` error | Check the key in console.anthropic.com and that the account has credit. Run `configure-ai.bat` again to replace it. |

## Start over

`stop.bat`, delete `apps\api\uni.db` (this deletes your local account and history), run `setup.bat`. To also reset
the secrets, delete the `uni-ai` entries in Windows Credential Manager first.

## Still stuck

Open an issue on the project's GitHub page with what you did, what you saw and the last lines of the relevant log.
Remove anything personal from the log first. Never post a key: UNI.AI never writes one to a log.
