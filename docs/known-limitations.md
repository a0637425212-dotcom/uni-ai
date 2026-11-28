# Known limitations: v0.1.0 Community Preview

What this release does not do, or has not been checked to do. Each line says how it was found.

## Installation

- **Windows only for the scripts.** `setup.bat`, `start.bat` and the rest are Windows (PowerShell 5.1+). The code
  itself is cross-platform; on macOS or Linux follow "For developers" in the README.
- **Internet needed for the first setup** (npm and Python packages, Python 3.12 through uv, one web font).
- **Fixed API port.** The extension calls `http://localhost:8000`; changing the API port needs an extension rebuild.
- The clean-install check for this release ran on the developer's machine, in fresh copies of the release zip,
  with Node.js and uv already installed. A machine without them, and the interactive prompts (adding a key,
  resetting a password), have not been tested end to end; the code behind them is covered by tests.
- Services start through Windows' process service (WMI). Some managed or antivirus-restricted computers block that;
  `start.bat` then says Windows could not start the service.

## Extension

- **Developer mode.** Not on the Chrome Web Store; Chrome shows a developer-mode notice while it is loaded.
- **Two sites.** The in-page button works on chatgpt.com and claude.ai. Gemini, Grok, Perplexity, DeepSeek and Le
  Chat have engine profiles (the Prompt Studio can write for them) but no in-page button.
- **Checked on chatgpt.com signed out** (27 November 2026, Chromium). Signed-in ChatGPT and claude.ai have not been
  checked by the developer in an automated run: claude.ai shows automated browsers a "verify you are human" page.
  [docs/extension-testing.md](extension-testing.md) is the manual check.
- Sites change their prompt box. When the button can't find it, use the side panel's Manual tab.

## Engine

- **The local engine is rule-based.** It restructures and specifies the prompt but writes less than a model does.
  Its results are labelled "Local engine".
- **NVIDIA's free developer access** is for development and evaluation under NVIDIA's API Trial Terms, with limits
  NVIDIA sets and can change. Measured latency and quality are in `evaluations/results/`, from the developer's runs.
- **Anthropic has not been called by the developer** (no key was available): the adapter is covered by tests with a
  fake client, not by a live call.
- Deep mode is measured on 8 runs only; there is no measured high-complexity prompt set yet.

## Accounts

- **No email.** Verification and reset emails aren't sent; `reset-password.bat` resets a password on the
  computer. A deployed version needs an email provider.
- **One computer.** The account and history live in that computer's database. There is no sync between computers.

## Other

- No automated browser end-to-end tests (the dashboard and extension were checked by hand and by scripted runs).
- No ESLint configuration (TypeScript runs in strict mode).
- No icon in the extension manifest (Chrome shows a letter); the brand has a wordmark but no logo yet.
- The MCP Hub supports remote (Streamable HTTP) servers only; local stdio servers and OAuth are not supported.
- UNI.AI's own plans and payments are not built (and not needed for the Community Preview).
