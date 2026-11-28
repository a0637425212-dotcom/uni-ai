"""Start the API the way the local Community Preview runs it: `python -m app.serve`.

UNI_HOST (default 127.0.0.1) and UNI_PORT (default 8000) choose the address. Outside production the API
refuses any address other than loopback: a local or development install has no email provider, accepts
any unpacked extension and may run with development defaults, so it must not be reachable from the network.
"""

import ipaddress
import os
import sys

import uvicorn

from app.config import get_settings

LOOPBACK_NAMES = {"localhost"}


def is_loopback(host: str) -> bool:
    if host.lower() in LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


def main() -> int:
    settings = get_settings()
    host = os.environ.get("UNI_HOST", "127.0.0.1")
    port = int(os.environ.get("UNI_PORT", "8000"))
    if settings.env != "production" and not is_loopback(host):
        print(
            f"Refusing to listen on {host}: UNI_ENV={settings.env} is for this computer only. "
            "Use 127.0.0.1, or deploy with UNI_ENV=production and its safeguards.",
            file=sys.stderr,
        )
        return 2
    uvicorn.run("app.main:app", host=host, port=port, proxy_headers=False, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
