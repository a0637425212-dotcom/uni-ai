"""Serve the static export (apps/web/out) the way a production host should, for local checks and Lighthouse.

gzip for text, long immutable caching for hashed `_next/static` files, revalidation for HTML, and the right type
for the extensionless Open Graph image. Not a production server: the real host should do the same with its own
config. Usage (from the repo root): python apps/web/scripts/serve_prod.py [port]
"""

from __future__ import annotations

import gzip
import sys
from functools import lru_cache
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "out"
TEXT = (".html", ".js", ".css", ".txt", ".json", ".svg", ".xml", ".map", ".webmanifest")


@lru_cache(maxsize=512)
def _gzipped(path: str, mtime: float) -> bytes:
    return gzip.compress(Path(path).read_bytes(), compresslevel=9)


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".txt": "text/plain"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def guess_type(self, path):  # noqa: ANN001
        if Path(path).name == "opengraph-image":
            return "image/png"
        return super().guess_type(path)

    def _cache_control(self, path: str) -> str:
        if "/_next/static/" in path:
            return "public, max-age=31536000, immutable"
        if path.endswith((".html", "/")) or path.endswith(".txt"):
            return "public, max-age=0, must-revalidate"
        return "public, max-age=3600"

    def send_head(self):  # noqa: ANN201
        fs_path = self.translate_path(self.path)
        p = Path(fs_path)
        if p.is_dir():
            if not self.path.split("?")[0].endswith("/"):
                return super().send_head()  # redirect to the trailing slash
            p = p / "index.html"
        if not p.is_file():
            return super().send_head()
        wants_gzip = "gzip" in self.headers.get("Accept-Encoding", "")
        body = p.read_bytes()
        encoded = False
        if wants_gzip and p.suffix in TEXT and len(body) > 1024:
            body = _gzipped(str(p), p.stat().st_mtime)
            encoded = True
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(str(p)))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", self._cache_control(self.path.split("?")[0]))
        self.send_header("Vary", "Accept-Encoding")
        self.send_header("X-Content-Type-Options", "nosniff")
        if encoded:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        from io import BytesIO

        return BytesIO(body)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 3100
    print(f"Serving {ROOT} with gzip and cache headers on http://127.0.0.1:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
