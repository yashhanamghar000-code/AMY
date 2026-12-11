"""Readable text and metadata from an HTML page (BeautifulSoup)."""

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from bs4 import BeautifulSoup

NOISE_TAGS = ("script", "style", "noscript", "svg", "nav", "footer", "header", "form", "aside", "iframe")
DATE_META = (
    ("property", "article:published_time"),
    ("name", "date"),
    ("name", "pubdate"),
    ("itemprop", "datePublished"),
    ("name", "dc.date"),
)


@dataclass
class Extracted:
    title: str
    description: str
    text: str
    published_at: str | None
    domain: str


def domain_of(url: str) -> str:
    host = urlparse(url).hostname or ""
    return host[4:] if host.startswith("www.") else host


def extract(html: str, url: str, *, max_chars: int = 4000) -> Extracted:
    soup = BeautifulSoup(html, "html.parser")

    title = ""
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        title = str(og_title["content"])
    elif soup.title and soup.title.string:
        title = soup.title.string
    description = ""
    for attrs in ({"name": "description"}, {"property": "og:description"}):
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content"):
            description = str(tag["content"])
            break
    published = None
    for key, value in DATE_META:
        tag = soup.find("meta", attrs={key: value})
        if tag and tag.get("content"):
            published = str(tag["content"])[:40]
            break
    if not published:
        time_tag = soup.find("time", attrs={"datetime": True})
        if time_tag:
            published = str(time_tag["datetime"])[:40]

    for tag in soup(NOISE_TAGS):
        tag.decompose()
    root = soup.find("article") or soup.find("main") or soup.body or soup
    blocks = []
    for node in root.find_all(["h1", "h2", "h3", "p", "li"]):
        text = " ".join(node.get_text(" ", strip=True).split())
        if len(text) >= 25 or node.name in {"h1", "h2", "h3"}:
            blocks.append(text)
    text = "\n".join(dict.fromkeys(blocks))  # drop repeated blocks, keep order
    if len(text) < 200:
        text = " ".join(root.get_text(" ", strip=True).split())
    text = re.sub(r"\s{3,}", "  ", text)[:max_chars]

    return Extracted(
        title=" ".join(title.split())[:200],
        description=" ".join(description.split())[:400],
        text=text,
        published_at=published,
        domain=domain_of(url),
    )
