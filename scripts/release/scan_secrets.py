"""Pre-publication scan: secrets, credentials, local databases and personal data.

    python scripts/release/scan_secrets.py            # files that would be published (tracked + untracked, not ignored)
    python scripts/release/scan_secrets.py --history  # also every blob and commit in the Git history

Prints findings with the matched value masked; exits 1 when something must be fixed before publishing.
Uses only the standard library and git. It is a guard, not a guarantee: read the findings, and run a dedicated
scanner (gitleaks, trufflehog) as well if you have one.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SECRET_PATTERNS = {
    "NVIDIA API key": r"nvapi-[A-Za-z0-9_\-]{20,}",
    "Anthropic API key": r"sk-ant-[A-Za-z0-9_\-]{20,}",
    "OpenAI-style key": r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}",
    "AWS access key": r"\bAKIA[0-9A-Z]{16}\b",
    "GitHub token": r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}",
    "Slack token": r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    "Google API key": r"\bAIza[0-9A-Za-z_\-]{35}\b",
    "Stripe live key": r"\b[rs]k_live_[0-9A-Za-z]{20,}",
    "Private key block": r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY",
    "JWT": r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    "Assigned secret": r"(?i)\b(?:[A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD|CREDENTIAL_KEY))\s*[=:]\s*['\"]?(?!<|\$|\{|\[|os\.|process\.|settings|get_|None|null|true|false|SecretStr)[A-Za-z0-9+/_\-]{24,}",
}
# Values that look like secrets but are documented test or placeholder values.
ALLOWED_VALUES = re.compile(r"dev-only-insecure-secret|nvapi-test|sk-ant-test|example|placeholder|xxxxxxxx|\*{6,}", re.I)

PERSONAL_PATTERNS = {
    "Windows user path": r"(?i)C:[\\/]+Users[\\/]+(?!Public|<|you|USER|%)[A-Za-z0-9._-]+",
    "Email address": r"\b[A-Za-z0-9._%+-]+@(?!(?:[A-Za-z0-9-]+\.)*example\.(?:com|org)|anthropic\.com|users\.noreply\.github\.com)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
}

RISKY_FILES = re.compile(
    r"(?i)(^|/)(\.env(\.[^/]*)?|[^/]*\.(db|sqlite|sqlite3|db-journal|pem|pfx|p12|key|keystore|jks)|id_rsa[^/]*|cookies?\.(json|txt)|credentials[^/]*\.json)$"
)
SAFE_FILES = re.compile(r"(?i)\.env\.example$")
SKIP_CONTENT = re.compile(r"(?i)\.(png|jpe?g|gif|webp|ico|woff2?|ttf|otf|zip|lock)$|package-lock\.json$|uv\.lock$")
# The scanner's own patterns would match themselves.
SELF = "scripts/release/scan_secrets.py"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout


def mask(value: str) -> str:
    return value if len(value) <= 8 else f"{value[:4]}…{value[-2:]} ({len(value)} chars)"


def scan_text(label: str, text: str, findings: list[tuple[str, str, str, str]]) -> None:
    for kind, pattern in SECRET_PATTERNS.items():
        for m in re.finditer(pattern, text):
            if not ALLOWED_VALUES.search(m.group(0)):
                findings.append(("SECRET", kind, label, mask(m.group(0))))
    for kind, pattern in PERSONAL_PATTERNS.items():
        for m in re.finditer(pattern, text):
            findings.append(("PERSONAL", kind, label, m.group(0)))


def published_files() -> list[str]:
    return [f for f in git("ls-files", "-co", "--exclude-standard").splitlines() if f]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args()
    findings: list[tuple[str, str, str, str]] = []

    for f in published_files():
        if RISKY_FILES.search(f) and not SAFE_FILES.search(f):
            findings.append(("FILE", "file that should not be published", f, ""))
        if f == SELF or SKIP_CONTENT.search(f):
            continue
        path = ROOT / f
        if path.is_file():
            scan_text(f, path.read_text(encoding="utf-8", errors="replace"), findings)

    if args.history:
        for line in git("rev-list", "--all", "--objects").splitlines():
            parts = line.split(" ", 1)
            if len(parts) == 2 and RISKY_FILES.search(parts[1]) and not SAFE_FILES.search(parts[1]):
                findings.append(("FILE", "file in Git history", parts[1], parts[0][:10]))
        for line in sorted(set(git("log", "--all", "--format=%an <%ae>|%cn <%ce>").replace("|", "\n").splitlines())):
            if line.strip():
                findings.append(("PERSONAL", "commit author/committer", "git history", line))
        log = git("log", "--all", "-p", "--no-color", "--format=commit %H")
        commit = "?"
        file = "?"
        for chunk in log.splitlines():
            if chunk.startswith("commit "):
                commit = chunk[7:17]
            elif chunk.startswith("+++ b/"):
                file = chunk[6:]
            elif chunk.startswith(("+", "-")) and not chunk.startswith(("+++", "---")) and file != SELF:
                if SKIP_CONTENT.search(file):
                    continue
                scan_text(f"history {commit} {file}", chunk[1:], findings)

    seen = set()
    blocking = 0
    for f in findings:
        if f in seen:
            continue
        seen.add(f)
        level, kind, where, value = f
        blocking += level in ("SECRET", "FILE")
        print(f"{level:8} {kind:32} {where}  {value}")
    print(f"\n{len(seen)} finding(s), {blocking} blocking (secrets or risky files). Personal data needs a decision.")
    return 1 if blocking or any(f[0] == "PERSONAL" for f in seen) else 0


if __name__ == "__main__":
    sys.exit(main())
