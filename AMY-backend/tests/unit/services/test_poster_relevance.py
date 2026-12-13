"""The poster picture must show the post's topic (e.g. "Carbon CO2 coming soon"), not the industry."""

from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.services import content_service
from app.services.image_prompt_builder import (
    build_image_prompt,
    colour_name,
    ensure_subject,
    mentions_subject,
    topic_subject,
)
from app.services.poster.layouts import STYLES


@pytest.mark.parametrize(
    ("topic", "subject"),
    [
        ("carbon co2 coming soon", "carbon co2"),
        ("Write a LinkedIn post about Carbon CO2 coming soon!", "carbon co2"),
        ("Our new solar panel launch", "solar panel"),
        ("", ""),
    ],
)
def test_topic_subject_drops_announcement_words(topic, subject):
    assert topic_subject(topic) == subject


def test_ensure_subject_adds_the_topic_to_an_off_topic_brief():
    off = "a warehouse worker scanning a parcel"
    assert ensure_subject(off, "Carbon CO2 coming soon").startswith("carbon co2, ")
    on = "factory chimneys releasing CO2 next to a green forest"
    assert ensure_subject(on, "Carbon CO2 coming soon") == on
    assert mentions_subject("CO2 clouds", "carbon co2")
    assert ensure_subject("", "Carbon CO2 coming soon") == "carbon co2"


def test_brand_colours_become_words_not_hex():
    assert colour_name("#0a66c2") and not colour_name("#0a66c2").startswith("#")
    assert colour_name("teal") == "teal"
    assert colour_name("not-a-colour") == ""
    prompt = build_image_prompt("carbon co2, chimneys", style="corporate", layout="bottom_band",
                                profile={"brand_colors": ["#0a66c2", "#ffb000"]})
    assert "#" not in prompt.positive
    assert "carbon co2" in prompt.positive
    assert "office" not in STYLES["corporate"]


def test_mock_copy_brief_follows_the_topic():
    copy = content_service._mock_copy(
        {"topic": "Carbon CO2 coming soon", "title": "Acme: Carbon CO2 coming soon", "hook": "Big news."},
        {"visual_style": "warehouse robots"},
    )
    assert "carbon co2" in copy["image_brief"].lower()
    assert "warehouse" not in copy["image_brief"].lower()


async def test_real_copy_sends_the_topic_and_repairs_an_off_topic_brief(monkeypatch):
    seen = {}

    class FakeAI:
        async def generate_json(self, **kwargs):
            seen.update(kwargs)
            return SimpleNamespace(data={
                "headline": "Carbon CO2: coming soon", "subtitle": "", "cta": "Stay tuned",
                "image_brief": "a warehouse worker scanning a parcel",
            })

    monkeypatch.setattr(get_settings(), "mock_mode", False)
    monkeypatch.setattr(content_service, "get_ai_manager", lambda: FakeAI())
    copy = await content_service.poster_copy(
        {"topic": "Carbon CO2 coming soon", "title": "Carbon CO2 coming soon", "body": "We launch soon."}, {}
    )
    assert "TOPIC: Carbon CO2 coming soon" in seen["input_text"]
    assert "warehouse" not in seen["instructions"]
    assert copy["image_brief"].startswith("carbon co2, ")
