"""SSRF protection for outbound MCP connections (spec §38).

Two layers:
1. `validate_url` checks the address a user enters: https only (plain http only to a private address in
   development, when allowed), no credentials in the URL, no unusual ports, a real host name.
2. `GuardedTransport` checks every connection the MCP SDK opens, not just the first: it resolves the host
   itself, refuses if any address is private, loopback, link-local (cloud metadata), multicast or reserved,
   then connects to the address it checked. TLS still verifies the certificate for the real host name
   (`sni_hostname`), so pinning the address can't be used to dodge certificate checks, and a DNS answer that
   changes between the check and the connection (DNS rebinding) can't reach an internal address.

Redirects are never followed by the client (the SDK follows only same-origin ones, which pass through this
transport again).
"""

import ipaddress
import socket
from urllib.parse import urlsplit

import anyio
import httpx2

MAX_URL_LENGTH = 2048
ALLOWED_PORTS = {None, 443, 8443, 80, 8080, 8000, 3000}


class BlockedAddress(ValueError):
    """The URL or the address it resolves to is not allowed."""


def is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if isinstance(ip, ipaddress.IPv6Address) and ip.sixtofour is not None:
        ip = ip.sixtofour
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or (isinstance(ip, ipaddress.IPv4Address) and ip in ipaddress.ip_network("100.64.0.0/10"))  # carrier NAT
    )


def validate_url(url: str, *, allow_private: bool) -> str:
    """Return the normalized URL or raise BlockedAddress with a message the user can act on."""
    url = url.strip()
    if len(url) > MAX_URL_LENGTH:
        raise BlockedAddress("The address is too long.")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise BlockedAddress("That isn't a valid address.") from exc
    if parts.scheme not in ("https", "http") or not parts.hostname:
        raise BlockedAddress("Use the server's https:// address.")
    if parts.username or parts.password:
        raise BlockedAddress("Don't put a user name or password in the address; add a token instead.")
    if parts.fragment:
        raise BlockedAddress("Remove the # part of the address.")
    if port not in ALLOWED_PORTS and not allow_private:
        raise BlockedAddress(f"Port {port} isn't allowed. Use 443 or a standard web port.")
    host = parts.hostname.rstrip(".").lower()
    literal = _literal_ip(host)
    if parts.scheme == "http" and not allow_private:
        raise BlockedAddress("Use https://. Plain http is only allowed for a local server in development.")
    if literal is not None and not is_public(literal) and not allow_private:
        raise BlockedAddress("That address is on a private network. UNI.AI only connects to public servers.")
    if host in ("localhost",) or host.endswith((".localhost", ".local", ".internal")):
        if not allow_private:
            raise BlockedAddress("That address is on a private network. UNI.AI only connects to public servers.")
    return parts._replace(netloc=parts.netloc.lower()).geturl()


def _literal_ip(host: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return None


async def resolve_checked(host: str, port: int, *, allow_private: bool) -> str:
    """Resolve `host` and return one address, refusing if ANY answer is non-public."""
    literal = _literal_ip(host)
    if literal is not None:
        addrs = [literal]
    else:
        try:
            infos = await anyio.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise BlockedAddress(f"Couldn't find the server {host}.") from exc
        addrs = [ipaddress.ip_address(str(info[4][0]).split("%")[0]) for info in infos]
    if not addrs:
        raise BlockedAddress(f"Couldn't find the server {host}.")
    if not allow_private and not all(is_public(a) for a in addrs):
        raise BlockedAddress("That server resolves to a private network address. UNI.AI only connects to public servers.")
    return str(addrs[0])


class GuardedTransport(httpx2.AsyncBaseTransport):
    """Resolve, check and pin the address for every request the MCP SDK sends."""

    def __init__(self, *, allow_private: bool, inner: httpx2.AsyncBaseTransport | None = None) -> None:
        self.allow_private = allow_private
        self.inner = inner or httpx2.AsyncHTTPTransport(retries=0)

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        url = request.url
        validate_url(str(url), allow_private=self.allow_private)
        host = url.host
        port = url.port or (443 if url.scheme == "https" else 80)
        ip = await resolve_checked(host, port, allow_private=self.allow_private)
        if _literal_ip(host) is None:
            request.url = url.copy_with(host=ip)
            request.headers["Host"] = host if url.port is None else f"{host}:{url.port}"
            if url.scheme == "https":
                request.extensions = {**request.extensions, "sni_hostname": host}
        return await self.inner.handle_async_request(request)

    async def aclose(self) -> None:
        await self.inner.aclose()
