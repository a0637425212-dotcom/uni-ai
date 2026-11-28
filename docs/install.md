# Installing the UNI.AI Community Preview (Windows)

About 10 minutes, most of it waiting for downloads. Everything installs inside the UNI.AI folder; nothing is
installed system-wide except the two prerequisites below. Every UNI.AI service listens on `127.0.0.1` only, so
other computers on your network can't reach it.

## 1. Prerequisites

| What | Version | Get it |
|---|---|---|
| Windows | 10 or 11 | |
| Node.js | 20.19 or newer (the LTS version) | https://nodejs.org |
| uv | any recent version | `winget install --id=astral-sh.uv -e`, or https://docs.astral.sh/uv/getting-started/installation/ |
| Google Chrome | recent | https://www.google.com/chrome/ |

uv downloads Python 3.12 for UNI.AI on its own: you don't need to install Python. After installing Node.js or uv,
**open a new window** so Windows picks them up. You also need an internet connection for the first setup and
about 3 GB of free disk.

`setup.bat` checks all of this and tells you what is missing.

## 2. Download

Download `uni-ai-0.1.0-community-preview.zip` from the project's **Releases** page on GitHub and check it against
`SHA256SUMS.txt` if you want:

```powershell
Get-FileHash .\uni-ai-0.1.0-community-preview.zip -Algorithm SHA256
```

Extract it to a folder you own, for example `Documents\UNI.AI`. Avoid `Program Files` (it needs administrator
rights) and cloud-synced folders (OneDrive slows the install down a lot).

If Windows blocks the scripts ("Windows protected your PC"), the zip carries the "downloaded from the internet"
mark: right-click the zip, **Properties**, tick **Unblock**, **OK**, and extract it again.

## 3. Setup

Double-click **`setup.bat`**. It:

1. checks Node.js, npm, uv and free disk space;
2. installs the JavaScript packages (`npm ci`) and the Python API (`uv sync`);
3. creates `apps\api\.env` with local settings and generates two secrets (the sign-in secret and the key that
   encrypts saved MCP tokens), stored in **Windows Credential Manager** under `uni-ai`;
4. creates the local database `apps\api\uni.db`;
5. builds the dashboard and the extension, and copies the extension to the **`extension`** folder;
6. asks whether you want to add an AI key now (the answer can be no: see step 6).

The details go to `logs\setup.log`. Running `setup.bat` again is safe: it keeps your settings, secrets and
database, and updates the rest.

## 4. Start

Double-click **`start.bat`**. The API and the dashboard start in the background (no extra windows) and your browser
opens **http://localhost:3001**. Closing the start window doesn't stop UNI.AI: use **`stop.bat`**.

Create your account: it lives only in the local database. There is no email: nothing to confirm.

## 5. The Chrome extension

1. Open `chrome://extensions`.
2. Turn on **Developer mode** (top right).
3. Click **Load unpacked** and choose the **`extension`** folder inside UNI.AI.
4. Pin UNI.AI from the puzzle-piece menu if you like.

Chrome shows a "developer mode extensions" notice at start-up while an unpacked extension is loaded: that is
expected for an extension that isn't on the Chrome Web Store.

**Use it.** Open chatgpt.com or claude.ai, write your prompt, click **UNI** on the prompt box (or the floating UNI
button), agree to the one-time notice, choose Quick, Deep or Auto, and click **Optimize**. Review the result and
click **Apply to chat box**, or **Copy**. You press Send yourself.

**Pair it (optional).** The extension works without an account. Pairing adds your skill preferences and synced
history: in the dashboard open **Devices**, click **Create pairing code**, then in the extension open the side
panel, **Settings**, and enter the code. Codes work once, for 10 minutes.

## 6. Choose the AI engine (optional)

Double-click **`configure-ai.bat`**:

- **Local engine** (default): no key, no account, no network call. Simpler results, labelled "Local engine".
- **NVIDIA API catalogue**: your own key from build.nvidia.com. Free developer access under NVIDIA's API Trial
  Terms of Service (development and evaluation), with limits NVIDIA sets.
- **Anthropic Claude**: your own key from console.anthropic.com. Billed to your Anthropic account: set a spend
  limit there first.

The key is typed into a hidden prompt and stored in Windows Credential Manager. Then run `stop.bat` and
`start.bat`. If the provider fails or is too slow, the local engine answers and says so. Paid providers are never
used as a fallback.

To remove your keys, open Windows **Credential Manager**, **Windows Credentials**, and delete the `uni-ai` entries
for `NVIDIA_API_KEY` or `ANTHROPIC_API_KEY`, then run `configure-ai.bat` and choose the local engine.

## Everyday use

| To | Do |
|---|---|
| start UNI.AI | `start.bat` |
| stop it | `stop.bat` |
| see whether it runs and how it is configured | `status.bat` |
| change the engine | `configure-ai.bat`, then restart |
| reset a forgotten password | `reset-password.bat` (signs every device out; pair the extension again) |
| read the logs | the `logs` folder |

## Update

Stop UNI.AI, extract the new version over the old folder (or into a new folder and copy `apps\api\uni.db` and
`apps\api\.env` across), run `setup.bat`, then click the reload icon on UNI.AI in `chrome://extensions`.

## Uninstall

1. `stop.bat`.
2. Remove UNI.AI in `chrome://extensions`.
3. Delete the `uni-ai` entries in Windows Credential Manager.
4. Delete the UNI.AI folder (this deletes the local database: export your data from dashboard **Settings** first
   if you want to keep it).

## Ports

| Service | Address | Change it |
|---|---|---|
| API | `127.0.0.1:8000` | `UNI_API_PORT`, but the extension expects 8000: keep it unless you rebuild the extension |
| Dashboard | `127.0.0.1:3001` | `UNI_DASHBOARD_PORT` before `setup.bat` and `start.bat` |

The API refuses to listen on any other address than loopback unless it runs with `UNI_ENV=production`, which has
its own requirements (PostgreSQL, an email provider, real secrets). The Community Preview isn't meant to be
exposed to a network.
