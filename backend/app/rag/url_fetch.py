"""SSRF-safe URL fetching for URL ingestion.

Rules: http/https only; hostnames resolved and *every* resolved address must
be public (private/loopback/link-local/reserved/multicast blocked); redirects
are followed manually (max 3) with re-validation of each hop; response size
capped; timeout enforced; only textual content types accepted.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import httpx

MAX_REDIRECTS = 3
DEFAULT_MAX_BYTES = 10 * 1024 * 1024
_ALLOWED_CONTENT_PREFIXES = ("text/html", "text/plain", "text/markdown", "application/json", "text/csv", "application/pdf")


class UrlFetchError(ValueError):
    pass


def _validate_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise UrlFetchError("Only http(s) URLs can be ingested")
    if not parsed.hostname:
        raise UrlFetchError("URL has no host")
    if parsed.username or parsed.password:
        raise UrlFetchError("URLs with embedded credentials are not allowed")
    return url


async def _resolve_and_check(hostname: str) -> None:
    # getaddrinfo is blocking; run in a thread via asyncio.
    import asyncio

    def _resolve():
        return socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)

    try:
        infos = await asyncio.to_thread(_resolve)
    except (socket.gaierror, UnicodeError) as exc:
        raise UrlFetchError(f"Could not resolve host '{hostname}'") from None
    if not infos:
        raise UrlFetchError(f"Could not resolve host '{hostname}'")
    for info in infos:
        sockaddr = info[4]
        ip_str = sockaddr[0] if sockaddr else ""
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            raise UrlFetchError(f"Host '{hostname}' resolved to an invalid address") from None
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise UrlFetchError(f"Host '{hostname}' resolves to a non-public address; URL ingestion blocked (SSRF protection)")


async def fetch_url(url: str, *, max_bytes: int = DEFAULT_MAX_BYTES, timeout: float = 15.0) -> tuple[bytes, str]:
    """Return (bytes, content_type). DNS is re-checked on every redirect hop."""
    current = _validate_url(url)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        for _ in range(MAX_REDIRECTS + 1):
            parsed = urlparse(current)
            await _resolve_and_check(parsed.hostname or "")
            try:
                resp = await client.get(current, headers={"User-Agent": "KrishiBondhu-URL-Ingest/1.0"})
            except httpx.HTTPError as exc:
                raise UrlFetchError(f"Could not fetch URL ({exc.__class__.__name__})") from None
            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("location")
                if not location:
                    raise UrlFetchError("Redirect without a Location header")
                from urllib.parse import urljoin

                current = _validate_url(urljoin(current, location))
                continue
            if resp.status_code != 200:
                raise UrlFetchError(f"URL fetch failed with HTTP {resp.status_code}")
            content_type = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
            if content_type and not any(content_type.startswith(p) for p in _ALLOWED_CONTENT_PREFIXES):
                raise UrlFetchError(f"URL content type '{content_type}' is not supported for ingestion")
            body = resp.content
            if len(body) > max_bytes:
                raise UrlFetchError(f"Remote content exceeds the {max_bytes} byte limit")
            return body, content_type or "text/html"
    raise UrlFetchError("Too many redirects while fetching URL")
