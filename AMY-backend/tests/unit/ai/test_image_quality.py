"""Bad-image guard: noise, black and blank frames are rejected; real-looking images pass."""

import random

from PIL import Image, ImageDraw, ImageFilter

from app.ai.image_quality import assess, assess_file
from app.ai.providers.mock import draw_abstract_background


def _noise(size=512, block=1, seed=1):
    rng = random.Random(seed)
    small = Image.new("RGB", (size // block, size // block))
    small.putdata([tuple(rng.randrange(256) for _ in range(3)) for _ in range((size // block) ** 2)])
    return small.resize((size, size), Image.NEAREST)


def _scene(size=512):
    """Sky gradient, ground, a few shapes and a little grain: photo-like."""
    image = Image.new("RGB", (size, size))
    draw = ImageDraw.Draw(image)
    for y in range(size):
        draw.line([(0, y), (size, y)], fill=(80 + y // 8, 120 + y // 10, 200 - y // 6))
    draw.rectangle((0, size * 2 // 3, size, size), fill=(70, 90, 60))
    draw.rectangle((size // 5, size // 3, size // 2, size * 2 // 3), fill=(150, 140, 130))
    draw.ellipse((size * 3 // 5, size // 8, size * 4 // 5, size * 3 // 8), fill=(250, 230, 160))
    return Image.blend(image, _noise(size, 1, 7), 0.06)


def test_pixel_noise_is_rejected():
    report = assess(_noise())
    assert not report.ok and report.reason == "noise"
    assert "noise" in report.message


def test_blocky_latent_noise_is_rejected():
    assert assess(_noise(1024, 8)).reason == "noise"
    assert assess(_noise(1024, 16)).reason == "noise"


def test_black_and_blank_frames_are_rejected():
    assert assess(Image.new("RGB", (256, 256), (3, 3, 3))).reason == "black"
    assert assess(Image.new("RGB", (256, 256), (120, 40, 200))).reason == "blank"


def test_photo_like_and_textured_images_pass():
    assert assess(_scene()).ok
    texture = _noise(512, 32).resize((512, 512), Image.BICUBIC).filter(ImageFilter.GaussianBlur(3))
    assert assess(texture).ok


def test_mock_backgrounds_pass(tmp_path):
    for seed in range(5):
        path = tmp_path / f"{seed}.png"
        draw_abstract_background(path, 1024, 1024, seed)
        assert assess_file(path).ok
