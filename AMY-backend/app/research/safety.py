"""Outbound URL guard: research may only fetch public http(s) pages (no SSRF)."""

import asyncio
import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeURLError(ValueError):
    pass


def normalize_url(url: str) -> str:
    url = (url or "").strip()
    if url and "://" not in url:
        url = "https://" + url
    return url


async def ensure_public_url(url: str) -> str:
    url = normalize_url(url)
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise UnsafeURLError("Only public http(s) addresses can be researched.")
    if parsed.username or parsed.password:
        raise UnsafeURLError("Addresses with credentials are not allowed.")
    host = parsed.hostname
    try:
        infos = await asyncio.to_thread(socket.getaddrinfo, host, None)
    except socket.gaierror as exc:
        raise UnsafeURLError("The address could not be resolved.") from exc
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if not address.is_global or address.is_multicast:
            raise UnsafeURLError("Private or local network addresses are not allowed.")
    return url
