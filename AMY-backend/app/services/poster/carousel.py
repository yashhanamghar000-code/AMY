"""
LinkedIn carousel ("document post"): one branded 4:5 page per slide, exported
as PNG pages and a single multi-page PDF (Pillow only, real fonts).

Page 1 is the cover (big title), the last page the call to action; the
pages in between carry a step number. Each page shows the brand name or
logo and "n / total".
"""

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from app.services.poster.poster_composer import (
    DEFAULT_ACCENT,
    DEFAULT_PRIMARY,
    fit_text,
    font,
    parse_hex,
    rgb,
    text_on,
)

PAGE = (1080, 1350)  # 4:5, LinkedIn's recommended document page


@dataclass
class CarouselSpec:
    slides: list[dict[str, str]]
    brand_name: str = ""
    primary_color: str = DEFAULT_PRIMARY
    accent_color: str = DEFAULT_ACCENT
    logo_path: Path | None = None
    fonts_dir: Path | None = None

    def __post_init__(self) -> None:
        self.primary_color = parse_hex(self.primary_color, DEFAULT_PRIMARY)
        self.accent_color = parse_hex(self.accent_color, DEFAULT_ACCENT)


def _mix(a: str, b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    ra = rgb(a)
    return tuple(int(ra[i] + (b[i] - ra[i]) * t) for i in range(3))  # type: ignore[return-value]


def render_page(spec: CarouselSpec, index: int) -> Image.Image:
    w, h = PAGE
    total = len(spec.slides)
    slide = spec.slides[index]
    cover, last = index == 0, index == total - 1
    primary, accent = spec.primary_color, spec.accent_color
    ink = text_on(primary)
    m = 90

    page = Image.new("RGB", PAGE, rgb(primary))
    draw = ImageDraw.Draw(page)
    # soft diagonal light so pages are not flat
    glow = _mix(primary, (255, 255, 255) if ink == "#ffffff" else (0, 0, 0), 0.06)
    draw.polygon([(w * 0.55, 0), (w, 0), (w, h * 0.45)], fill=glow)
    draw.rectangle((m, m, m + 120, m + 12), fill=rgb(accent))

    # header: brand
    if spec.logo_path and spec.logo_path.is_file():
        with Image.open(spec.logo_path) as logo:
            logo = logo.convert("RGBA")
            logo.thumbnail((260, 70))
            page.paste(logo, (m, h - m - logo.height), logo)
    elif spec.brand_name:
        f = font("semibold", 30, spec.fonts_dir)
        draw.text((m, h - m - 36), spec.brand_name.upper(), font=f, fill=ink)

    counter = font("semibold", 30, spec.fonts_dir)
    label = f"{index + 1} / {total}"
    draw.text((w - m - counter.getlength(label), h - m - 36), label, font=counter, fill=ink)

    top = m + 80
    if not cover and not last:
        step = font("bold", 120, spec.fonts_dir)
        draw.text((m, top - 10), f"{index:02d}", font=step, fill=rgb(accent))
        top += 170

    box_w = w - 2 * m
    title_font, title_lines, title_lh = fit_text(
        slide.get("title") or " ", "bold", max_width=box_w, max_height=520 if cover else 380,
        max_lines=5 if cover else 4, start=110 if cover else 84, minimum=44, line_spacing=1.12,
        fonts_dir=spec.fonts_dir,
    )
    y = top + (140 if cover else 0)
    for line in title_lines:
        draw.text((m, y), line, font=title_font, fill=ink)
        y += title_lh
    body = (slide.get("body") or "").strip()
    if body:
        y += 40
        body_font, body_lines, body_lh = fit_text(
            body, "regular", max_width=box_w, max_height=h - y - m - 120, max_lines=9,
            start=54 if not cover else 46, minimum=30, line_spacing=1.4, fonts_dir=spec.fonts_dir,
        )
        for line in body_lines:
            draw.text((m, y), line, font=body_font, fill=ink)
            y += body_lh
    if cover:
        hint = font("semibold", 34, spec.fonts_dir)
        label = "Swipe for more"
        draw.text((m, h - m - 120), label, font=hint, fill=rgb(accent))
        x = m + hint.getlength(label) + 24  # arrow drawn as a shape (no glyph needed)
        y = h - m - 120 + 24
        draw.line((x, y, x + 44, y), fill=rgb(accent), width=5)
        draw.polygon([(x + 44, y - 12), (x + 62, y), (x + 44, y + 12)], fill=rgb(accent))
    return page


def render_carousel(spec: CarouselSpec, folder: Path) -> dict[str, Path | list[Path]]:
    """Write page PNGs and one PDF into ``folder``."""

    folder.mkdir(parents=True, exist_ok=True)
    pages = [render_page(spec, i) for i in range(len(spec.slides))]
    pngs: list[Path] = []
    for i, page in enumerate(pages, 1):
        path = folder / f"page-{i}.png"
        page.save(path, "PNG", optimize=True)
        pngs.append(path)
    pdf = folder / "carousel.pdf"
    pages[0].save(pdf, "PDF", save_all=True, append_images=pages[1:], resolution=144)
    return {"pdf": pdf, "pages": pngs}
