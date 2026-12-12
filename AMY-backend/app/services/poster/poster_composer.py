"""
Poster composition: generated background + accurate typography.

The image model only paints the visual. Headline, subtitle, CTA button,
brand name and logo are laid out here and rendered with real fonts, so the
text is always spelled correctly and on-brand.

One layout ``plan`` (a list of drawing operations) is rendered two ways:
* Pillow -> PNG / JPEG (what is published)
* SVG    -> an editable vector version with the background embedded
"""

import base64
import io
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.services.poster.layouts import RATIOS, Box, normalize_layout, normalize_ratio

FONT_DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "poppins"
FONT_FILES = {
    "bold": "Poppins-Bold.ttf",
    "semibold": "Poppins-SemiBold.ttf",
    "regular": "Poppins-Regular.ttf",
}
FONT_FAMILY_CSS = "Poppins, 'Segoe UI', Arial, sans-serif"

DEFAULT_PRIMARY = "#0f172a"
DEFAULT_ACCENT = "#2563eb"


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------


@dataclass
class PosterSpec:
    headline: str
    subtitle: str = ""
    cta: str = ""
    brand_name: str = ""
    primary_color: str = DEFAULT_PRIMARY
    accent_color: str = DEFAULT_ACCENT
    layout: str = "bottom_band"
    ratio: str = "1:1"
    logo_path: Path | None = None
    fonts_dir: Path | None = None
    #: small label above the headline ("WE'RE HIRING", "NEW", "WEBINAR · 12 MAR")
    badge: str = ""
    #: credit line at the bottom ("Source: example.com"); required for numbers
    source: str = ""
    #: chart layout: [{"label": str, "value": float}], up to 6 bars
    chart: list[dict[str, Any]] = field(default_factory=list)
    chart_unit: str = ""

    def __post_init__(self) -> None:
        self.badge = " ".join(self.badge.split())[:40]
        self.source = " ".join(self.source.split())[:120]
        self.chart = clean_chart(self.chart)
        self.chart_unit = " ".join(self.chart_unit.split())[:12]
        self.headline = " ".join(self.headline.split())[:140]
        self.subtitle = " ".join(self.subtitle.split())[:220]
        self.cta = " ".join(self.cta.split())[:40]
        self.brand_name = " ".join(self.brand_name.split())[:60]
        self.primary_color = parse_hex(self.primary_color, DEFAULT_PRIMARY)
        self.accent_color = parse_hex(self.accent_color, DEFAULT_ACCENT)
        self.layout = normalize_layout(self.layout)
        self.ratio = normalize_ratio(self.ratio)

    @property
    def size(self) -> tuple[int, int]:
        return RATIOS[self.ratio]


def clean_chart(items: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        label = " ".join(str(item.get("label", "")).split())[:40]
        try:
            value = float(item.get("value"))
        except (TypeError, ValueError):
            continue
        if label and value >= 0:
            out.append({"label": label, "value": value})
    return out[:6]


# ---------------------------------------------------------------------------
# Colours and fonts
# ---------------------------------------------------------------------------


def parse_hex(value: str | None, default: str) -> str:
    text = (value or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) == 6:
        try:
            int(text, 16)
            return f"#{text.lower()}"
        except ValueError:
            pass
    return default


def rgb(hex_color: str) -> tuple[int, int, int]:
    text = parse_hex(hex_color, "#000000").lstrip("#")
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def luminance(hex_color: str) -> float:
    def channel(c: int) -> float:
        v = c / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = rgb(hex_color)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def text_on(background_hex: str) -> str:
    """Black or white, whichever reads better on the background."""

    return "#111827" if luminance(background_hex) > 0.45 else "#ffffff"


@lru_cache(maxsize=128)
def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def font(weight: str, size: int, fonts_dir: Path | None = None) -> ImageFont.FreeTypeFont:
    for directory in (fonts_dir, FONT_DIR):
        if directory:
            path = directory / FONT_FILES[weight]
            if path.is_file():
                return _font(str(path), size)
    raise FileNotFoundError("Poster fonts are missing.")


def wrap(text: str, fnt: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if fnt.getlength(trial) <= max_width:
            current = trial
            continue
        if current:
            lines.append(current)
        # A single word longer than the line is cut with an ellipsis.
        while fnt.getlength(word) > max_width and len(word) > 1:
            word = word[:-2] + "…"
        current = word
    if current:
        lines.append(current)
    return lines


def fit_text(
    text: str,
    weight: str,
    *,
    max_width: int,
    max_height: int,
    max_lines: int,
    start: int,
    minimum: int,
    line_spacing: float = 1.15,
    fonts_dir: Path | None = None,
) -> tuple[ImageFont.FreeTypeFont, list[str], int]:
    """Largest font size whose wrapped text fits the box."""

    size = start
    while True:
        fnt = font(weight, size, fonts_dir)
        lines = wrap(text, fnt, max_width)
        line_h = int(size * line_spacing)
        # A word wider than the box would be cut ("foreca…"): try a smaller size first.
        words_fit = all(fnt.getlength(word) <= max_width for word in text.split())
        fits = words_fit and len(lines) <= max_lines and line_h * len(lines) <= max_height
        if fits or size <= minimum:
            if len(lines) > max_lines:
                lines = lines[:max_lines]
                lines[-1] = lines[-1].rstrip(".,;: ") + "…"
            return fnt, lines, line_h
        size -= 2


# ---------------------------------------------------------------------------
# Layout plan
# ---------------------------------------------------------------------------


@dataclass
class Plan:
    width: int
    height: int
    ops: list[dict[str, Any]] = field(default_factory=list)

    def add(self, kind: str, **data: Any) -> None:
        self.ops.append({"kind": kind, **data})


def _text_block(
    plan: Plan,
    spec: PosterSpec,
    box: Box,
    *,
    color: str,
    align: str,
    vertical: str = "top",
    cta_fill: str,
    cta_text: str,
) -> None:
    """Headline, subtitle and CTA stacked inside ``box``."""

    w, h = plan.width, plan.height
    unit = min(w, h)
    narrow = box.w < unit * 0.5
    max_head_lines = 6 if narrow else 4

    # Shrink the whole block (headline, subtitle, button) until it fits.
    scale = 1.0
    while True:
        gap = int(unit * 0.025 * scale)
        head_font, head_lines, head_lh = fit_text(
            spec.headline or " ",
            "bold",
            max_width=box.w,
            max_height=box.h,
            max_lines=max_head_lines,
            start=int(unit * (0.07 if narrow else 0.085) * scale),
            minimum=int(unit * 0.03),
            line_spacing=1.12,
            fonts_dir=spec.fonts_dir,
        )
        sub_font = sub_lines = None
        sub_lh = 0
        if spec.subtitle:
            sub_font, sub_lines, sub_lh = fit_text(
                spec.subtitle,
                "regular",
                max_width=box.w,
                max_height=box.h,
                max_lines=4 if narrow else 3,
                start=max(int(unit * 0.02), int(head_font.size * 0.45)),
                minimum=int(unit * 0.02),
                line_spacing=1.35,
                fonts_dir=spec.fonts_dir,
            )
        if not spec.headline:
            head_lines, head_lh = [], 0
        cta_h = int(unit * 0.075 * max(scale, 0.7)) if spec.cta else 0
        badge_h = int(unit * 0.052 * max(scale, 0.7)) if spec.badge else 0
        total = head_lh * len(head_lines)
        if badge_h:
            total += badge_h + gap
        if sub_lines:
            total += gap + sub_lh * len(sub_lines)
        if cta_h:
            total += gap * 2 + cta_h
        if not head_lines and not sub_lines:
            total -= gap * 2
        if total <= box.h or scale <= 0.45:
            break
        scale -= 0.06

    y = box.y if vertical == "top" else box.y + max(0, (box.h - total) // 2)

    def x_for(width: float) -> int:
        if align == "center":
            return int(box.x + (box.w - width) / 2)
        return box.x

    if badge_h:
        badge_font = font("semibold", int(badge_h * 0.46), spec.fonts_dir)
        pad = int(badge_h * 0.5)
        badge_w = int(badge_font.getlength(spec.badge.upper()) + pad * 2 + spec.badge.count(" ") * 0)
        bx = x_for(badge_w)
        plan.add("rect", box=Box(bx, y, badge_w, badge_h), fill=cta_fill, radius=badge_h // 2)
        plan.add("text", text=spec.badge.upper(), x=bx + pad,
                 y=y + (badge_h - int(badge_font.size * 1.2)) // 2 + int(badge_font.size * 0.05),
                 weight="semibold", size=badge_font.size, color=cta_text)
        y += badge_h + gap

    for line in head_lines:
        plan.add("text", text=line, x=x_for(head_font.getlength(line)), y=y,
                 weight="bold", size=head_font.size, color=color)
        y += head_lh
    if sub_lines and sub_font:
        y += gap
        for line in sub_lines:
            plan.add("text", text=line, x=x_for(sub_font.getlength(line)), y=y,
                     weight="regular", size=sub_font.size, color=color, opacity=0.9)
            y += sub_lh
    if cta_h:
        if head_lines or sub_lines:
            y += gap * 2
        cta_font = font("semibold", int(cta_h * 0.42), spec.fonts_dir)
        pad = int(cta_h * 0.55)
        cta_w = int(cta_font.getlength(spec.cta)) + pad * 2
        cx = x_for(cta_w)
        plan.add("rect", box=Box(cx, y, cta_w, cta_h), fill=cta_fill, radius=cta_h // 2)
        plan.add(
            "text",
            text=spec.cta,
            x=cx + pad,
            y=y + (cta_h - int(cta_font.size * 1.2)) // 2 + int(cta_font.size * 0.05),
            weight="semibold",
            size=cta_font.size,
            color=cta_text,
        )


def _brand(plan: Plan, spec: PosterSpec, x: int, y: int, *, color: str, align: str = "left") -> None:
    unit = min(plan.width, plan.height)
    logo_h = int(unit * 0.07)
    if spec.logo_path and spec.logo_path.is_file():
        plan.add("logo", box=Box(x, y, logo_h * 3, logo_h), path=str(spec.logo_path), align=align)
        return
    if spec.brand_name:
        size = int(unit * 0.03)
        plan.add("text", text=spec.brand_name.upper(), x=x, y=y + (logo_h - size) // 2,
                 weight="semibold", size=size, color=color, letter=0.08)


def build_plan(spec: PosterSpec) -> Plan:
    w, h = spec.size
    plan = Plan(w, h)
    unit = min(w, h)
    m = int(unit * 0.065)  # outer margin
    primary, accent = spec.primary_color, spec.accent_color

    if spec.layout == "left_panel":
        panel_w = int(w * (0.46 if w >= h else 0.5))
        plan.add("image", box=Box(panel_w, 0, w - panel_w, h))
        plan.add("rect", box=Box(0, 0, panel_w, h), fill=primary)
        plan.add("rect", box=Box(panel_w - int(unit * 0.012), 0, int(unit * 0.012), h), fill=accent)
        color = text_on(primary)
        _brand(plan, spec, m, m, color=color)
        top = m + int(unit * 0.11)
        _text_block(plan, spec, Box(m, top, panel_w - 2 * m, h - top - m), color=color,
                    align="left", vertical="center", cta_fill=accent, cta_text=text_on(accent))

    elif spec.layout == "top_banner":
        banner_h = int(h * (0.36 if h >= w else 0.42))
        plan.add("image", box=Box(0, banner_h, w, h - banner_h))
        plan.add("rect", box=Box(0, 0, w, banner_h), fill=primary)
        plan.add("rect", box=Box(0, banner_h, w, int(unit * 0.012)), fill=accent)
        color = text_on(primary)
        _brand(plan, spec, m, int(m * 0.7), color=color)
        top = int(m * 0.7) + int(unit * 0.1)
        cta = spec.cta
        spec_no_cta = PosterSpec(**{**spec.__dict__, "cta": ""})
        _text_block(plan, spec_no_cta, Box(m, top, w - 2 * m, banner_h - top - int(m * 0.6)),
                    color=color, align="left", vertical="center", cta_fill=accent, cta_text=text_on(accent))
        if cta:
            cta_spec = PosterSpec(**{**spec.__dict__, "headline": "", "subtitle": "", "badge": ""})
            _text_block(plan, cta_spec, Box(m, h - m - int(unit * 0.08), w - 2 * m, int(unit * 0.08)),
                        color=color, align="left", vertical="top", cta_fill=accent,
                        cta_text=text_on(accent))

    elif spec.layout == "centered":
        plan.add("image", box=Box(0, 0, w, h))
        plan.add("rect", box=Box(0, 0, w, h), fill="#000000", opacity=0.45)
        _brand(plan, spec, m, m, color="#ffffff")
        _text_block(plan, spec, Box(int(m * 1.6), m * 2, w - int(m * 3.2), h - m * 4),
                    color="#ffffff", align="center", vertical="center",
                    cta_fill=accent, cta_text=text_on(accent))

    elif spec.layout == "quote":
        plan.add("image", box=Box(0, 0, w, h))
        plan.add("rect", box=Box(0, 0, w, h), fill=primary, opacity=0.88)
        color = text_on(primary)
        mark = font("bold", int(unit * 0.32), spec.fonts_dir)
        plan.add("text", text="\u201c", x=m - int(unit * 0.01), y=int(m * 0.6), weight="bold",
                 size=mark.size, color=accent)
        _brand(plan, spec, m, h - m - int(unit * 0.07), color=color)
        top = m + int(unit * 0.24)
        _text_block(plan, spec, Box(m, top, w - 2 * m, h - top - m - int(unit * 0.11)),
                    color=color, align="left", vertical="center", cta_fill=accent,
                    cta_text=text_on(accent))

    elif spec.layout == "stat":
        image_h = int(h * 0.4)
        plan.add("image", box=Box(0, 0, w, image_h))
        plan.add("rect", box=Box(0, image_h, w, h - image_h), fill=primary)
        plan.add("rect", box=Box(0, image_h, w, int(unit * 0.012)), fill=accent)
        color = text_on(primary)
        _brand(plan, spec, m, m, color="#ffffff")
        number_font, number_lines, number_lh = fit_text(
            spec.headline or " ", "bold", max_width=w - 2 * m, max_height=int(h * 0.22),
            max_lines=1, start=int(unit * 0.24), minimum=int(unit * 0.08), line_spacing=1.05,
            fonts_dir=spec.fonts_dir,
        )
        y = image_h + int(m * 0.7)
        for line in number_lines:
            plan.add("text", text=line, x=m, y=y, weight="bold", size=number_font.size, color=accent)
            y += number_lh
        rest = PosterSpec(**{**spec.__dict__, "headline": "", "badge": ""})
        _text_block(plan, rest, Box(m, y + int(m * 0.2), w - 2 * m, h - y - m - int(unit * 0.06)),
                    color=color, align="left", vertical="top", cta_fill=accent, cta_text=text_on(accent))

    elif spec.layout == "chart":
        panel_w = int(w * (0.42 if w >= h else 1.0))
        stacked = w < h  # portrait / square: text on top, chart below
        if stacked:
            text_h = int(h * 0.42)
            plan.add("rect", box=Box(0, 0, w, text_h), fill=primary)
            plan.add("image", box=Box(0, text_h, w, h - text_h))
            plan.add("rect", box=Box(0, text_h, w, h - text_h), fill="#ffffff", opacity=0.9)
            chart_box = Box(m, text_h + m, w - 2 * m, h - text_h - 2 * m - int(unit * 0.04))
            text_box = Box(m, m + int(unit * 0.1), w - 2 * m, text_h - m - int(unit * 0.12))
        else:
            plan.add("rect", box=Box(0, 0, panel_w, h), fill=primary)
            plan.add("image", box=Box(panel_w, 0, w - panel_w, h))
            plan.add("rect", box=Box(panel_w, 0, w - panel_w, h), fill="#ffffff", opacity=0.9)
            chart_box = Box(panel_w + m, m, w - panel_w - 2 * m, h - 2 * m - int(unit * 0.04))
            text_box = Box(m, m + int(unit * 0.11), panel_w - 2 * m, h - 2 * m - int(unit * 0.11))
        color = text_on(primary)
        _brand(plan, spec, m, m if not stacked else int(m * 0.7), color=color)
        _text_block(plan, spec, text_box, color=color, align="left", vertical="center",
                    cta_fill=accent, cta_text=text_on(accent))
        _bars(plan, spec, chart_box, accent)

    else:  # bottom_band
        band_h = int(h * (0.42 if h >= w else 0.5))
        plan.add("image", box=Box(0, 0, w, h))
        fade = int(band_h * 0.35)
        plan.add("gradient", box=Box(0, h - band_h - fade, w, fade), color=primary,
                 top_opacity=0.0, bottom_opacity=0.92)
        plan.add("rect", box=Box(0, h - band_h, w, band_h), fill=primary, opacity=0.92)
        plan.add("rect", box=Box(m, h - band_h, int(unit * 0.12), int(unit * 0.01)), fill=accent)
        color = text_on(primary)
        _brand(plan, spec, m, m, color="#ffffff")
        _text_block(plan, spec, Box(m, h - band_h + int(m * 0.8), w - 2 * m, band_h - int(m * 1.6)),
                    color=color, align="left", vertical="center", cta_fill=accent,
                    cta_text=text_on(accent))
    if spec.source:
        size = max(14, int(unit * 0.02))
        src = font("regular", size, spec.fonts_dir)
        label = spec.source if spec.source.lower().startswith("source") else f"Source: {spec.source}"
        tw = int(src.getlength(label))
        pad = int(size * 0.6)
        bx, by = w - tw - 2 * pad - int(m * 0.5), h - size * 2 - int(m * 0.35)
        plan.add("rect", box=Box(bx, by, tw + 2 * pad, int(size * 1.7)), fill="#000000", opacity=0.45,
                 radius=int(size * 0.4))
        plan.add("text", text=label, x=bx + pad, y=by + int(size * 0.2), weight="regular", size=size,
                 color="#ffffff")
    return plan


def _bars(plan: Plan, spec: PosterSpec, box: Box, accent: str) -> None:
    """Horizontal bar chart (labels above bars, values at the bar end)."""

    items = spec.chart
    if not items:
        return
    unit = min(plan.width, plan.height)
    ink = "#111827"
    top_value = max(item["value"] for item in items) or 1.0
    row_h = min(int(box.h / len(items)), int(unit * 0.17))
    label_size = max(16, int(row_h * 0.24))
    bar_h = max(10, int(row_h * 0.36))
    value_font = font("bold", label_size, spec.fonts_dir)
    y = box.y + max(0, (box.h - row_h * len(items)) // 2)
    widest = max(value_font.getlength(_format_value(i["value"], spec.chart_unit)) for i in items)
    max_bar = box.w - int(widest) - int(unit * 0.03)
    for item in items:
        value_text = _format_value(item["value"], spec.chart_unit)
        bar_w = max(int(unit * 0.01), int(max_bar * item["value"] / top_value))
        plan.add("text", text=item["label"], x=box.x, y=y, weight="semibold", size=label_size, color=ink)
        bar_y = y + int(label_size * 1.45)
        plan.add("rect", box=Box(box.x, bar_y, max_bar, bar_h), fill="#e5e7eb", radius=bar_h // 2)
        plan.add("rect", box=Box(box.x, bar_y, bar_w, bar_h), fill=accent, radius=bar_h // 2)
        plan.add("text", text=value_text, x=box.x + bar_w + int(unit * 0.015),
                 y=bar_y + (bar_h - int(label_size * 1.2)) // 2, weight="bold", size=label_size, color=ink)
        y += row_h


def _format_value(value: float, unit: str) -> str:
    text = f"{value:,.1f}".rstrip("0").rstrip(".")
    if unit in {"%", "x"}:
        return f"{text}{unit}"
    if unit in {"$", "€", "£", "₹"}:
        return f"{unit}{text}"
    return f"{text} {unit}".strip()


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _cover(image: Image.Image, w: int, h: int) -> Image.Image:
    return ImageOps.fit(image.convert("RGB"), (w, h), Image.LANCZOS, centering=(0.5, 0.45))


def _logo_image(path: str, box: Box) -> Image.Image:
    logo = Image.open(path).convert("RGBA")
    logo.thumbnail((box.w, box.h), Image.LANCZOS)
    return logo


def render_png(background: Image.Image, spec: PosterSpec, plan: Plan | None = None) -> Image.Image:
    plan = plan or build_plan(spec)
    canvas = Image.new("RGBA", (plan.width, plan.height), (0, 0, 0, 255))

    for op in plan.ops:
        kind = op["kind"]
        if kind == "image":
            b: Box = op["box"]
            canvas.paste(_cover(background, b.w, b.h), (b.x, b.y))
        elif kind == "rect":
            b = op["box"]
            alpha = int(255 * op.get("opacity", 1.0))
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            ImageDraw.Draw(layer).rounded_rectangle(
                (b.x, b.y, b.x + b.w, b.y + b.h),
                radius=op.get("radius", 0),
                fill=(*rgb(op["fill"]), alpha),
            )
            canvas = Image.alpha_composite(canvas, layer)
        elif kind == "gradient":
            b = op["box"]
            r, g, bl = rgb(op["color"])
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(layer)
            t0, t1 = op["top_opacity"], op["bottom_opacity"]
            for i in range(max(1, b.h)):
                a = int(255 * (t0 + (t1 - t0) * i / max(1, b.h - 1)))
                draw.line([(b.x, b.y + i), (b.x + b.w, b.y + i)], fill=(r, g, bl, a))
            canvas = Image.alpha_composite(canvas, layer)
        elif kind == "logo":
            b = op["box"]
            logo = _logo_image(op["path"], b)
            canvas.alpha_composite(logo, (b.x, b.y + (b.h - logo.height) // 2))
        elif kind == "text":
            fnt = font(op["weight"], op["size"], spec.fonts_dir)
            alpha = int(255 * op.get("opacity", 1.0))
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(layer)
            text = op["text"]
            spacing = op.get("letter")
            if spacing:
                x = op["x"]
                for ch in text:
                    draw.text((x, op["y"]), ch, font=fnt, fill=(*rgb(op["color"]), alpha))
                    x += fnt.getlength(ch) + op["size"] * spacing
            else:
                draw.text((op["x"], op["y"]), text, font=fnt, fill=(*rgb(op["color"]), alpha))
            canvas = Image.alpha_composite(canvas, layer)
    return canvas.convert("RGB")


def render_svg(background: Image.Image, spec: PosterSpec, plan: Plan | None = None) -> str:
    plan = plan or build_plan(spec)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{plan.width}" height="{plan.height}" '
        f'viewBox="0 0 {plan.width} {plan.height}">',
        f"<style>text{{font-family:{FONT_FAMILY_CSS};}}</style>",
    ]
    grad_id = 0
    for op in plan.ops:
        kind = op["kind"]
        if kind == "image":
            b = op["box"]
            buf = io.BytesIO()
            _cover(background, b.w, b.h).save(buf, "JPEG", quality=88)
            data = base64.b64encode(buf.getvalue()).decode()
            parts.append(
                f'<image x="{b.x}" y="{b.y}" width="{b.w}" height="{b.h}" '
                f'href="data:image/jpeg;base64,{data}"/>'
            )
        elif kind == "rect":
            b = op["box"]
            parts.append(
                f'<rect x="{b.x}" y="{b.y}" width="{b.w}" height="{b.h}" rx="{op.get("radius", 0)}" '
                f'fill="{op["fill"]}" fill-opacity="{op.get("opacity", 1.0)}"/>'
            )
        elif kind == "gradient":
            b = op["box"]
            grad_id += 1
            parts.append(
                f'<defs><linearGradient id="g{grad_id}" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="0" stop-color="{op["color"]}" stop-opacity="{op["top_opacity"]}"/>'
                f'<stop offset="1" stop-color="{op["color"]}" stop-opacity="{op["bottom_opacity"]}"/>'
                f'</linearGradient></defs><rect x="{b.x}" y="{b.y}" width="{b.w}" height="{b.h}" '
                f'fill="url(#g{grad_id})"/>'
            )
        elif kind == "logo":
            b = op["box"]
            logo = _logo_image(op["path"], b)
            buf = io.BytesIO()
            logo.save(buf, "PNG")
            data = base64.b64encode(buf.getvalue()).decode()
            parts.append(
                f'<image x="{b.x}" y="{b.y + (b.h - logo.height) // 2}" width="{logo.width}" '
                f'height="{logo.height}" href="data:image/png;base64,{data}"/>'
            )
        elif kind == "text":
            weight = {"bold": 700, "semibold": 600, "regular": 400}[op["weight"]]
            # Pillow draws from the top of the text box; SVG uses the baseline.
            baseline = op["y"] + int(op["size"] * 0.98)
            spacing = f' letter-spacing="{op["size"] * op["letter"]:.1f}"' if op.get("letter") else ""
            parts.append(
                f'<text x="{op["x"]}" y="{baseline}" font-size="{op["size"]}" font-weight="{weight}" '
                f'fill="{op["color"]}" fill-opacity="{op.get("opacity", 1.0)}"{spacing}>'
                f"{escape(op['text'])}</text>"
            )
    parts.append("</svg>")
    return "".join(parts)


def save(image: Image.Image, path: Path, fmt: str = "png") -> Path:
    fmt = fmt.lower()
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt in {"jpg", "jpeg"}:
        path = path.with_suffix(".jpg")
        image.convert("RGB").save(path, "JPEG", quality=92, optimize=True, progressive=True)
    else:
        path = path.with_suffix(".png")
        image.save(path, "PNG", optimize=True)
    return path
