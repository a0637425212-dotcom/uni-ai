"""Build the Community Preview release files into release/ (maintainers only; users never run this).

    python scripts/release/build_release.py [--skip-extension-build]

Produces, for the version in package.json:
  release/uni-ai-<v>-community-preview.zip   the source a user extracts and runs setup.bat in
  release/uni-ai-extension-<v>.zip           the extension, prebuilt for the local API (no source maps)
  release/SHA256SUMS.txt                     checksums of both
  release/RELEASE_NOTES.md                   the CHANGELOG section for this version

The source zip holds the files Git would publish (tracked plus untracked, minus .gitignore'd), so build it from a
clean, tagged commit for a real release. It refuses to build when the secret scan finds anything blocking.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "release"
# Development-only files that a user's install doesn't need.
EXCLUDE = re.compile(r"^(\.claude/|\.vscode/|release/)")


def run(cmd: list[str], cwd: Path = ROOT, shell: bool = False) -> str:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True, shell=shell).stdout


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-extension-build", action="store_true")
    args = parser.parse_args()
    version = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]

    scan = subprocess.run([sys.executable, str(ROOT / "scripts/release/scan_secrets.py")], cwd=ROOT, capture_output=True, text=True)
    print(scan.stdout.strip().splitlines()[-1] if scan.stdout.strip() else "scan: no output")
    if scan.returncode != 0:
        print(scan.stdout)
        print("Refusing to build: fix the findings above first.")
        return 1

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()

    files = [f for f in run(["git", "ls-files", "-co", "--exclude-standard"]).splitlines() if f and not EXCLUDE.match(f)]
    files = [f for f in files if (ROOT / f).is_file()]
    src_zip = OUT / f"uni-ai-{version}-community-preview.zip"
    top = f"uni-ai-{version}"
    with zipfile.ZipFile(src_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(files):
            z.write(ROOT / f, f"{top}/{f}")
    print(f"{src_zip.name}: {len(files)} files, {src_zip.stat().st_size / 1e6:.1f} MB")

    if not args.skip_extension_build:
        run(["npm", "run", "build", "-w", "@uni/extension"], shell=True)
    dist = ROOT / "apps" / "extension" / "dist"
    manifest = json.loads((dist / "manifest.json").read_text(encoding="utf-8"))
    ext_zip = OUT / f"uni-ai-extension-{version}.zip"
    with zipfile.ZipFile(ext_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(dist.rglob("*")):
            if p.is_file() and p.suffix != ".map":
                z.write(p, f"uni-ai-extension/{p.relative_to(dist).as_posix()}")
    print(f"{ext_zip.name}: manifest {manifest['version']}, hosts {manifest.get('host_permissions')}")

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    m = re.search(rf"^## {re.escape(version)}.*?(?=^## |\Z)", changelog, re.S | re.M)
    notes = (m.group(0) if m else f"## {version}\n") + (
        "\n### Install\n\nDownload `uni-ai-" + version + "-community-preview.zip`, extract it, run `setup.bat`, then "
        "`start.bat`. Full guide: docs/install.md. The separate extension zip is the same extension `setup.bat` builds, "
        "for people who want to inspect it; it needs the local API to do anything.\n"
    )
    (OUT / "RELEASE_NOTES.md").write_text(notes, encoding="utf-8")
    sums = "".join(f"{sha256(p)}  {p.name}\n" for p in (src_zip, ext_zip))
    (OUT / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
    print(sums.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
