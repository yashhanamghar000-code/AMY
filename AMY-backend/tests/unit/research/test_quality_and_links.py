from datetime import datetime, timezone

from app.research.quality import annotate, score_source
from app.services.intelligence_service import extract_links

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


def test_recent_official_fully_read_source_scores_high():
    q = score_source({"url": "https://stats.example.gov/report", "published_at": "2026-05-01"},
                     text_chars=3000, now=NOW)
    assert q["label"] == "high" and q["score"] >= 90
    assert "Official / academic domain" in q["reasons"] and "Full page was read" in q["reasons"]


def test_old_undated_or_biased_sources_score_lower():
    old = score_source({"url": "https://blog.test/a", "published_at": "2021-01-01"}, now=NOW)
    assert "More than 2 years old" in old["reasons"]
    undated = score_source({"url": "http://blog.test/a"}, text_chars=100, now=NOW)
    assert undated["label"] == "low"
    assert {"Publication date unknown", "Not served over https", "Only a short snippet was available"} <= set(
        undated["reasons"]
    )
    rival = score_source({"url": "https://rival.test", "source_type": "competitor_site",
                          "published_at": "2026-05-20"}, now=NOW)
    assert "Competitor's own site (one-sided)" in rival["reasons"]


def test_annotate_uses_evidence_length():
    sources = [{"url": "https://a.test/x", "published_at": None}]
    out = annotate(sources, [{"url": "https://a.test/x", "text": "y" * 2000}])
    assert "Full page was read" in out[0]["quality"]["reasons"] and "quality" not in sources[0]


def test_extract_links_keeps_same_site_headlines():
    html = """
    <html><body><nav><a href="/about">About our wonderful company today</a></nav>
    <h2><a href="/blog/new-forecasting-feature">Our new forecasting feature is here</a></h2>
    <h2><a href="https://www.rival.test/blog/q3-report#top">Q3 report: what we learned this quarter</a></h2>
    <article><h2><a href="https://other.test/x">An external article that should be skipped</a></h2></article>
    <article><h2><a href="/blog/short">Short</a></h2></article>
    <article><h2><a href="mailto:x@rival.test">Mail us about anything you like please</a></h2></article>
    </body></html>"""
    links = extract_links(html, "https://www.rival.test/blog")
    assert links == [
        {"title": "Our new forecasting feature is here", "url": "https://www.rival.test/blog/new-forecasting-feature"},
        {"title": "Q3 report: what we learned this quarter", "url": "https://www.rival.test/blog/q3-report"},
    ]
