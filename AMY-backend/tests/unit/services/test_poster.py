"""Poster composer, layouts and image prompt builder (CPU only)."""

import io

import pytest
from PIL import Image

from app.ai import prompt_manager
from app.services.image_prompt_builder import build_image_prompt
from app.services.poster.layouts import LAYOUTS, RATIOS
from app.services.poster.poster_composer import PosterSpec, parse_hex, render_png, render_svg, save, text_on


def background(w=512, h=512):
    return Image.new("RGB", (w, h), (30, 60, 90))


@pytest.mark.parametrize("ratio", list(RATIOS))
@pytest.mark.parametrize("layout", list(LAYOUTS))
def test_every_layout_and_ratio_renders_at_linkedin_size(ratio, layout):
    spec = PosterSpec(
        headline="Forecast demand weekly, not quarterly",
        subtitle="How retail teams cut stock-outs by planning with live data",
        cta="Read more",
        brand_name="Acme Analytics",
        layout=layout,
        ratio=ratio,
    )
    image = render_png(background(), spec)
    assert image.size == RATIOS[ratio]
    svg = render_svg(background(), spec)
    assert svg.startswith("<svg") and "Read more" in svg


def test_svg_escapes_text():
    spec = PosterSpec(headline='<script>alert("x")</script> & co', brand_name="A&B")
    svg = render_svg(background(), spec)
    assert "<script>" not in svg and "&amp;" in svg


def test_save_png_and_jpeg(tmp_path):
    image = render_png(background(), PosterSpec(headline="Hello"))
    png = save(image, tmp_path / "p.png", "png")
    jpg = save(image, tmp_path / "p.jpg", "jpeg")
    assert png.read_bytes().startswith(b"\x89PNG")
    assert jpg.read_bytes().startswith(b"\xff\xd8")
    with Image.open(io.BytesIO(jpg.read_bytes())) as decoded:
        assert decoded.mode == "RGB"


def test_colour_helpers():
    assert parse_hex("#ABC", "#000000") == "#aabbcc"
    assert parse_hex("red", "#123456") == "#123456"
    assert text_on("#ffffff") != text_on("#000000")


def test_image_prompt_uses_brief_style_and_brand():
    prompt = build_image_prompt(
        "warehouse shelves at dawn", style="tech", layout="left_panel", profile={"brand_colors": ["#0a66c2"]}
    )
    assert "warehouse shelves at dawn" in prompt.positive
    assert prompt.style == "tech"
    assert "text" in prompt.negative.lower()
    fallback = build_image_prompt("", style="nonsense")
    assert fallback.positive and fallback.style == "corporate"


def test_prompt_manager_validation():
    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {"n": {"type": "integer"}, "items": {"type": "array", "items": {"type": "string"}}},
        "required": ["n", "items"],
    }
    assert prompt_manager.validate({"n": 1, "items": ["a"]}, schema) == []
    assert prompt_manager.validate({"n": "1", "items": [2], "extra": 1}, schema)
    assert prompt_manager.extract_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}


def test_image_brief_loses_text_requests_but_keeps_the_scene():
    from app.services.image_prompt_builder import build_image_prompt, clean_brief

    assert clean_brief('A poster with the headline "Ship faster" over a warehouse, soft light') == (
        "a warehouse, soft light"
    )
    assert "logo" not in clean_brief("team in an office showing the logo of Acme, warm light")
    assert clean_brief("the team's desk at dawn") == "the team's desk at dawn"
    prompt = build_image_prompt("a lighthouse at dawn", style="cinematic")
    assert prompt.positive.startswith("a lighthouse at dawn, cinematic photograph")
    assert "no text" in prompt.positive
    assert "typography" in prompt.negative and "logo" in prompt.negative


def test_fit_text_shrinks_instead_of_cutting_long_words():
    from app.services.poster.poster_composer import fit_text

    fnt, lines, _ = fit_text(
        "How often teams review forecasts", "bold", max_width=300, max_height=1000, max_lines=6,
        start=90, minimum=20,
    )
    assert not any("…" in line for line in lines)
    assert all(fnt.getlength(line) <= 300 for line in lines)
