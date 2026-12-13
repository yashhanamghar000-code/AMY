"""The poster picture must show the post's topic (e.g. "Carbon CO2 coming soon"), not the industry."""

from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.services import content_service
from app.services.image_prompt_builder import (
    build_image_prompt,
    colour_name,
    concrete_scene,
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


def test_ensure_subject_replaces_an_off_topic_brief_with_a_scene_of_the_topic():
    off = "a warehouse worker scanning a parcel"
    fixed = ensure_subject(off, "Carbon CO2 coming soon")
    assert "warehouse" not in fixed and "smokestacks" in fixed and "carbon" in fixed
    on = "factory chimneys releasing CO2 next to a green forest"
    assert ensure_subject(on, "Carbon CO2 coming soon") == on
    assert mentions_subject("CO2 clouds", "carbon co2")
    assert "smokestacks" in ensure_subject("", "Carbon CO2 coming soon")
    trucks = ensure_subject("a parcel", "Electric trucks")
    assert trucks == "electric trucks, realistic photo of electric trucks"


def test_concrete_scenes_for_abstract_topics():
    assert "smokestacks" in concrete_scene("carbon co2")
    assert "solar" in concrete_scene("sustainability report")
    assert "neural network" in concrete_scene("ai retail")
    assert concrete_scene("") == ""


def test_brand_visual_style_does_not_pull_the_picture_to_the_industry():
    prompt = build_image_prompt("smokestacks beside a forest", profile={"visual_style": "warehouse robots"})
    assert prompt.positive.startswith("smokestacks beside a forest")
    assert "warehouse" not in prompt.positive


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
    assert "smokestacks" in copy["image_brief"] and "carbon" in copy["image_brief"]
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
    assert "warehouse" not in copy["image_brief"] and "smokestacks" in copy["image_brief"]


async def test_check_local_ai_topic_prints_each_step(monkeypatch, tmp_path, capsys):
    from app.ai.interfaces import ImageResult
    from app.ai.manager import AIManager, get_ai_manager
    from scripts import check_local_ai

    for key in ("MOCK_MODE", "AI_PROVIDER", "AI_IMAGE_PROVIDER"):
        monkeypatch.setenv(key, "mock")  # restored afterwards; the script overrides them

    async def fake_json(self, **kwargs):
        return SimpleNamespace(data={
            "headline": "Carbon CO2: coming soon", "subtitle": "", "cta": "Stay tuned",
            "image_brief": "a modern office team in a meeting",
        })

    async def fake_image(self, *, prompt, output_path, options=None):
        fake_image.prompt = prompt
        return ImageResult(file_path=str(tmp_path / "x.png"), mime_type="image/png", seed=1)

    monkeypatch.setattr(AIManager, "generate_json", fake_json)
    monkeypatch.setattr(AIManager, "generate_image", fake_image)
    monkeypatch.setattr(check_local_ai, "OUT", tmp_path)
    try:
        assert await check_local_ai.check_topic("Carbon CO2 coming soon", "corporate") == 0
    finally:
        get_settings.cache_clear()
        get_ai_manager.cache_clear()
    out = capsys.readouterr().out
    assert "image brief:" in out and "SDXL prompt:" in out
    assert fake_image.prompt.startswith("tall factory smokestacks") and "office" not in fake_image.prompt
