from app.services import adapt_service as a

PROFILE = {"preferred_hashtags": ["Retail", "#Forecasting", "AI"]}


def _post(body: str, **kw):
    return {
        "hook": "Stock-outs cost more than you think.",
        "body": body,
        "cta": "What is your plan?",
        "hashtags": ["#Inventory", "#Retail"],
        **kw,
    }


def test_short_post_fits_one_x_post_with_two_hashtags():
    x = a.adapt_x(_post("Forecast weekly."), PROFILE)
    assert x["parts"] == [x["text"]]
    assert x["text"].endswith("#Inventory #Retail")
    assert a.x_length(x["text"]) <= 280


def test_long_post_becomes_a_numbered_thread_within_limits():
    body = " ".join(
        f"Point number {i} explains one practical inventory habit for retail teams." for i in range(12)
    )
    x = a.adapt_x(_post(body + " Read https://example.com/" + "a" * 120), PROFILE)
    n = len(x["parts"])
    assert n > 2 and x["parts"][0].endswith(f" 1/{n}") and x["parts"][-1].endswith(f" {n}/{n}")
    assert all(a.x_length(p) <= 280 for p in x["parts"])
    assert "thread" in x["notes"][0]
    assert a.x_length("see https://example.com/" + "a" * 100) == 4 + 23  # links count as 23


def test_instagram_replaces_links_adds_hashtags_and_respects_limit():
    ig = a.adapt_instagram(_post("Details at https://acme.test/blog. " + "More words here. " * 200), PROFILE)
    assert "https://" not in ig["text"] and "(link in bio)" in ig["text"]
    assert len(ig["text"]) <= 2200
    assert ig["text"].endswith("#Inventory #Retail #Forecasting #AI")  # deduplicated, max 5
    assert any("link in bio" in n for n in ig["notes"]) and any("2,200" in n for n in ig["notes"])


def test_adapt_lists_three_networks_with_poster_sizes():
    versions = a.adapt(_post("Short."), PROFILE)
    assert [(v["platform"], v["ratio"]) for v in versions] == [
        ("instagram", "4:5"),
        ("x", "16:9"),
        ("facebook", "1:1"),
    ]
    fb = versions[2]
    assert fb["text"].endswith("#Inventory #Retail #Forecasting") and fb["length"] == len(fb["text"])
