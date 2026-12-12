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
    "quote": "Large quote on brand colour, image faintly behind",
    "stat": "Image on top, one big number with its label below",
    "chart": "Headline panel plus a bar chart of your numbers",
}

LAYOUT_LABELS: dict[str, str] = {
    "bottom_band": "Bottom band",
    "left_panel": "Side panel",
    "centered": "Centred headline",
    "top_banner": "Top banner",
    "quote": "Quote",
    "stat": "Key number",
    "chart": "Bar chart",
}

# Poster templates: a starting point (layout, style, badge, default texts and
# where the background comes from). Everything stays editable afterwards.
# background: "ai" = generated image, "brand" = brand-colour gradient (no GPU).
TEMPLATES: dict[str, dict] = {
    "quote": {
        "label": "Quote",
        "description": "A customer or leadership quote with the speaker's name.",
        "layout": "quote", "style": "minimal", "background": "brand", "badge": "",
        "fields": {"headline": "The quote", "subtitle": "Who said it (name, role)"},
        "sample": {"headline": "We cut stockouts in half by planning every week.",
                   "subtitle": "Operations lead, retail customer"},
    },
    "stat": {
        "label": "Key number",
        "description": "One number from your research, with its source.",
        "layout": "stat", "style": "minimal", "background": "brand", "badge": "",
        "fields": {"headline": "The number (e.g. 62%)", "subtitle": "What it means", "source": "Source"},
        "sample": {"headline": "62%", "subtitle": "of teams review results every week",
                   "source": "example.com"},
    },
    "chart": {
        "label": "Chart",
        "description": "Compare up to 6 numbers as a bar chart.",
        "layout": "chart", "style": "minimal", "background": "brand", "badge": "",
        "fields": {"headline": "Chart title", "subtitle": "One-line takeaway", "source": "Source"},
        "sample": {"headline": "How often teams review results", "subtitle": "Weekly reviews lead.",
                   "source": "example.com",
                   "chart": [{"label": "Weekly", "value": 62}, {"label": "Monthly", "value": 41},
                             {"label": "Quarterly", "value": 17}], "chart_unit": "%"},
    },
    "event": {
        "label": "Event",
        "description": "Webinar or event: date in the badge, register button.",
        "layout": "top_banner", "style": "people", "background": "ai", "badge": "Webinar",
        "fields": {"headline": "Event title", "badge": "Type and date (e.g. Webinar · 12 March)",
                   "cta": "Button"},
        "sample": {"headline": "Forecasting in practice: live Q&A", "badge": "Webinar · 12 March",
                   "cta": "Register now"},
    },
    "hiring": {
        "label": "We're hiring",
        "description": "Job post: role, one line about the team, apply button.",
        "layout": "left_panel", "style": "people", "background": "ai", "badge": "We're hiring",
        "fields": {"headline": "Role", "subtitle": "Why join", "cta": "Button"},
        "sample": {"headline": "Senior Data Analyst", "subtitle": "Help retailers plan smarter.",
                   "cta": "Apply now", "badge": "We're hiring"},
    },
    "launch": {
        "label": "Product launch",
        "description": "New product or feature announcement.",
        "layout": "centered", "style": "product", "background": "ai", "badge": "New",
        "fields": {"headline": "Product name / promise", "subtitle": "What it does", "cta": "Button"},
        "sample": {"headline": "Weekly forecasts, now built in",
                   "subtitle": "See next week's demand per store.", "cta": "Learn more", "badge": "New"},
    },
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
