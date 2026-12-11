"""Research engine: search parsing, extraction, URL safety, citations (offline)."""

import pytest

from app.core.config import Settings
from app.research.extractor import extract
from app.research.models import ResearchBundle, Source
from app.research.research_engine import ResearchEngine, filter_cited_sources
from app.research.safety import UnsafeURLError, ensure_public_url
from app.research.search import WebSearch, parse_duckduckgo

DDG_HTML = """
<div class="result result--ad"><a class="result__a" href="https://ads.example/x">Ad</a></div>
<div class="result"><a class="result__a"
  href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fnews.example.com%2Fa&amp;rut=1">Forecasting news</a>
  <a class="result__snippet">Retail demand is changing.</a></div>
<div class="result"><a class="result__a" href="https://blog.example.org/b">Blog</a></div>
<div class="result"><a class="result__a" href="javascript:alert(1)">Bad</a></div>
"""

PAGE = """<html><head><title>Fallback</title>
<meta property="og:title" content="Demand forecasting in 2026">
<meta name="description" content="What changed">
<meta property="article:published_time" content="2026-03-01T10:00:00Z">
<script>var secret = 1;</script></head>
<body><nav>Menu</nav><article><p>Retailers now forecast weekly.</p><p>Second paragraph.</p></article>
<footer>Footer</footer></body></html>"""


def test_parse_duckduckgo_resolves_redirects_and_skips_ads():
    results = parse_duckduckgo(DDG_HTML, limit=5)
    assert [r.url for r in results] == ["https://news.example.com/a", "https://blog.example.org/b"]
    assert results[0].snippet == "Retail demand is changing."
    assert results[0].domain == "news.example.com"


def test_extract_main_text_without_scripts_or_navigation():
    page = extract(PAGE, "https://www.example.com/post", max_chars=1000)
    assert page.title == "Demand forecasting in 2026"
    assert page.domain == "example.com"
    assert "Retailers now forecast weekly." in page.text
    assert "secret" not in page.text and "Menu" not in page.text
    assert page.published_at and page.published_at.startswith("2026-03-01")


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/x",
        "http://localhost:8000",
        "http://10.0.0.5",
        "file:///etc/passwd",
        "http://user:pw@example.com",
        "http://[::1]/",
        "http://169.254.169.254/latest",
    ],
)
async def test_private_and_odd_urls_are_rejected(url):
    with pytest.raises(UnsafeURLError):
        await ensure_public_url(url)


class FakeSearch(WebSearch):
    name = "fake"

    def __init__(self, results):
        self.results = results
        self.queries = []

    async def search(self, query, *, limit=6):
        self.queries.append(query)
        return [Source(url=u, title=u, domain="x", snippet="s") for u in self.results][:limit]


async def test_engine_searches_fetches_and_adds_sites():
    fetched = []

    async def fetcher(url):
        fetched.append(url)
        if "broken" in url:
            raise OSError("down")
        return url, PAGE

    search = FakeSearch(["https://a.example/1", "https://b.example/2", "https://broken.example/3"])
    engine = ResearchEngine(Settings(research_fetch_pages=3), search=search, fetcher=fetcher)
    bundle = await engine.research(
        "demand forecasting", context="retail", sites=[("https://acme.example", "company_site")]
    )
    assert search.queries == ["demand forecasting", "demand forecasting retail"]
    assert bundle.sources[0].url == "https://acme.example"
    assert bundle.sources[0].source_type == "company_site"
    by_url = {s.url: s for s in bundle.sources}
    assert by_url["https://a.example/1"].fetched is True
    assert by_url["https://broken.example/3"].fetched is False
    context = bundle.as_context()
    assert "[1]" in context and "Retailers now forecast weekly." in context


async def test_empty_search_is_reported_not_invented():
    engine = ResearchEngine(Settings(), search=FakeSearch([]), fetcher=None)
    bundle = await engine.research("nothing")
    assert bundle.sources == []
    assert bundle.notes
    assert "No web sources" in bundle.as_context()


def test_invented_citations_are_dropped():
    bundle = ResearchBundle(
        topic="t", sources=[Source(url="https://real.example/a", title="Real", domain="real.example")]
    )
    kept = filter_cited_sources(
        [
            {"url": "https://real.example/a/", "title": "x"},
            {"url": "https://made-up.example", "title": "Fake"},
        ],
        bundle,
    )
    assert [k["url"] for k in kept] == ["https://real.example/a"]
    fallback = filter_cited_sources([{"url": "https://made-up.example"}], bundle)
    assert [k["url"] for k in fallback] == ["https://real.example/a"]
