"""Download public pages for research: size-capped, redirect-checked, HTML only."""

import logging
from urllib.parse import urljoin

import httpx

from app.research.safety import UnsafeURLError, ensure_public_url

logger = logging.getLogger(__name__)

MAX_BYTES = 2_000_000
MAX_REDIRECTS = 4
USER_AGENT = (
    "Mozilla/5.0 (compatible; AMY-Research/1.0; +https://github.com/) "
    "AppleWebKit/537.36 (KHTML, like Gecko)"
)


class FetchError(Exception):
    pass


async def fetch_html(
    url: str,
    *,
    timeout: float = 15.0,
    transport: httpx.AsyncBaseTransport | None = None,
    check_url=ensure_public_url,
) -> tuple[str, str]:
    """Return (final_url, html). Raises FetchError."""

    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"}
    async with httpx.AsyncClient(
        timeout=timeout, headers=headers, transport=transport, follow_redirects=False
    ) as client:
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            try:
                current = await check_url(current)
            except UnsafeURLError as exc:
                raise FetchError(str(exc)) from exc
            try:
                async with client.stream("GET", current) as response:
                    if response.is_redirect and response.headers.get("location"):
                        current = urljoin(current, response.headers["location"])
                        continue
                    if response.status_code >= 400:
                        raise FetchError(f"HTTP {response.status_code}")
                    ctype = response.headers.get("content-type", "")
                    if "html" not in ctype and "xml" not in ctype:
                        raise FetchError("Not an HTML page.")
                    chunks: list[bytes] = []
                    size = 0
                    async for chunk in response.aiter_bytes():
                        size += len(chunk)
                        if size > MAX_BYTES:
                            break
                        chunks.append(chunk)
                    encoding = response.encoding or "utf-8"
                    return current, b"".join(chunks).decode(encoding, errors="replace")
            except httpx.HTTPError as exc:
                raise FetchError(type(exc).__name__) from exc
        raise FetchError("Too many redirects.")


async def fetch_rendered(url: str, *, timeout: float = 20.0) -> tuple[str, str]:
    """JavaScript-rendered page via Playwright (optional dependency)."""

    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise FetchError("Playwright is not installed.") from exc
    url = await ensure_public_url(url)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        try:
            page = await browser.new_page(user_agent=USER_AGENT)
            await page.goto(url, timeout=timeout * 1000, wait_until="domcontentloaded")
            return page.url, await page.content()
        finally:
            await browser.close()
