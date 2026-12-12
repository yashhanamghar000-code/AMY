"""Poster sizes, the matching SDXL generation sizes, and layout names."""

from dataclasses import dataclass

# Final export size per aspect ratio (LinkedIn-friendly).
RATIOS: dict[str, tuple[int, int]] = {
    "1:1": (1080, 1080),      # feed square
    "4:5": (1080, 1350),      # feed portrait (most screen space)
    "1.91:1": (1200, 628),    # link / landscape
    "16:9": (1920, 1080),     # presentation / video cover
    "9:16": (1080, 1920),     # story
}

# Closest SDXL-native size (about 1 megapixel, multiples of 64).
GENERATION_SIZES: dict[str, tuple[int, int]] = {
    "1:1": (1024, 1024),
    "4:5": (896, 1152),
    "1.91:1": (1344, 704),
    "16:9": (1344, 768),
    "9:16": (768, 1344),
}

LAYOUTS: dict[str, str] = {
    "bottom_band": "Image with a brand-colour text band at the bottom",
    "left_panel": "Brand-colour panel on the left, image on the right",
    "centered": "Full image, darkened, centred headline",
    "top_banner": "Headline banner on top, image below",
}

LAYOUT_LABELS: dict[str, str] = {
    "bottom_band": "Bottom band",
    "left_panel": "Side panel",
    "centered": "Centred headline",
    "top_banner": "Top banner",
}

STYLES: dict[str, str] = {
    "corporate": "clean corporate photography, soft natural light, modern office, professional",
    "tech": "futuristic technology concept art, glowing abstract shapes, deep blue tones",
    "minimal": "minimalist flat design, lots of negative space, soft pastel gradient",
    "bold": "bold vibrant colors, dynamic composition, high contrast, energetic",
    "product": "studio product photography, clean background, dramatic lighting, sharp focus",
    "illustration": "modern vector illustration, flat colors, friendly, editorial style",
    "people": "candid documentary photo of real people at work, natural expressions, "
    "shallow depth of field, warm natural light",
    "isometric": "clean isometric 3d illustration, soft shadows, pastel palette, miniature scene",
    "cinematic": "cinematic photograph, dramatic rim lighting, rich contrast, 35mm film look",
    "flatlay": "top-down flat lay photograph on a clean desk, neatly arranged objects, soft daylight",
}

STYLE_LABELS: dict[str, str] = {
    "corporate": "Corporate photo",
    "tech": "Technology",
    "minimal": "Minimal",
    "bold": "Bold colours",
    "product": "Product shot",
    "illustration": "Illustration",
    "people": "People at work",
    "isometric": "Isometric 3D",
    "cinematic": "Cinematic",
    "flatlay": "Flat lay",
}

# The composer draws the real text and logo, so the picture must have none.
DEFAULT_NEGATIVE = (
    "text, letters, words, typography, writing, title, caption, label, signage, sign, "
    "watermark, logo, brand name, trademark, signature, numbers, chart, infographic, "
    "screen with text, user interface, blurry, low quality, distorted, deformed hands, "
    "extra fingers, cropped, jpeg artifacts, nsfw"
)


def normalize_ratio(value: str | None, default: str = "1:1") -> str:
    value = (value or "").strip()
    return value if value in RATIOS else default


def normalize_layout(value: str | None, default: str = "bottom_band") -> str:
    value = (value or "").strip()
    return value if value in LAYOUTS else default


def normalize_style(value: str | None, default: str = "corporate") -> str:
    value = (value or "").strip().lower()
    return value if value in STYLES else default


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    w: int
    h: int
