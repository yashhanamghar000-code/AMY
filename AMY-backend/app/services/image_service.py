"""
Poster pipeline: copy -> image prompt -> background image -> composition -> storage.

Used by the creative agent (full run) and by the re-render endpoint
(new text / layout on the same background, no GPU needed).

Saved per poster (all through ``storage_backends``, never only in memory):
* the generated background (asset_type ``background``)
* the poster as PNG, JPEG and SVG (asset_type ``poster``; the PNG is the
  main file, the others are listed in ``formats``)
"""

import asyncio
import logging
import shutil
import tempfile
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from PIL import Image

from app.agents.brand import company_name
from app.ai.interfaces import ImageOptions
from app.ai.manager import get_ai_manager
from app.core.config import get_settings
from app.core.tenancy import current_workspace_id
from app.repositories import get_store
from app.services import content_service
from app.services.image_prompt_builder import build_image_prompt
from app.services.poster.carousel import CarouselSpec, render_carousel
from app.services.poster.layouts import (
    GENERATION_SIZES,
    TEMPLATES,
    normalize_layout,
    normalize_ratio,
    normalize_style,
)
from app.services.poster.poster_composer import PosterSpec, render_png, render_svg, save
from app.storage_backends import get_storage

logger = logging.getLogger(__name__)

Progress = Callable[[str, int], Awaitable[None]]

MIME = {"png": "image/png", "jpg": "image/jpeg", "svg": "image/svg+xml", "pdf": "application/pdf"}


async def _no_progress(message: str, percent: int) -> None:
    return None


@dataclass
class PosterOptions:
    ratio: str = "1:1"
    layout: str = "bottom_band"
    style: str = "corporate"
    headline: str | None = None
    subtitle: str | None = None
    cta: str | None = None
    image_brief: str | None = None
    negative_prompt: str = ""
    seed: int | None = None
    #: template id (``layouts.TEMPLATES``): fills layout/style/badge/background defaults
    template: str | None = None
    badge: str | None = None
    source: str | None = None
    chart: list[dict[str, Any]] | None = None
    chart_unit: str | None = None
    #: "ai" (generated, GPU) | "brand" (brand-colour gradient) | "photo" (uploaded)
    background: str | None = None
    background_asset_id: str | None = None
    #: "fast" (default workflow) | "high" (quality workflow, slower)
    quality: str | None = None

    def normalized(self) -> "PosterOptions":
        template = TEMPLATES.get(self.template or "")
        if template:
            self.layout = self.layout or template["layout"]
            self.style = self.style or template["style"]
            self.background = self.background or template["background"]
            if self.badge is None:
                self.badge = template.get("badge") or ""
        else:
            self.template = None
        self.ratio = normalize_ratio(self.ratio, get_settings().poster_default_ratio)
        self.layout = normalize_layout(self.layout, get_settings().poster_default_layout)
        self.style = normalize_style(self.style)
        if self.background_asset_id and not self.background:
            self.background = "photo"
        self.background = self.background if self.background in BACKGROUNDS else "ai"
        self.quality = "high" if self.quality == "high" else "fast"
        return self


BACKGROUNDS = ("ai", "brand", "photo")
EXTRA_FIELDS = ("badge", "source", "chart", "chart_unit")


def brand_colors(profile: dict[str, Any]) -> tuple[str, str]:
    colors = [c for c in (profile.get("brand_colors") or []) if isinstance(c, str)]
    primary = colors[0] if colors else "#0f172a"
    accent = colors[1] if len(colors) > 1 else "#2563eb"
    return primary, accent


def _key(asset_id: str, ext: str) -> str:
    return f"workspaces/{current_workspace_id()}/images/{asset_id}.{ext}"


async def _logo_file(profile: dict[str, Any], folder: Path) -> Path | None:
    logo_id = profile.get("logo_asset_id")
    if not logo_id:
        return None
    asset = await get_store().get_asset(str(logo_id))
    if not asset or not asset.get("storage_key"):
        return None
    try:
        data = await get_storage().read(asset["storage_key"])
    except Exception:
        logger.info("Brand logo could not be read; poster made without it.")
        return None
    path = folder / "logo"
    path.write_bytes(data)
    return path


async def _poster_spec(
    copy: dict[str, Any], options: PosterOptions, profile: dict[str, Any], work: Path
) -> PosterSpec:
    primary, accent = brand_colors(profile)
    return PosterSpec(
        headline=copy.get("headline") or "",
        subtitle=copy.get("subtitle") or "",
        cta=copy.get("cta") or "",
        brand_name=company_name(profile),
        primary_color=primary,
        accent_color=accent,
        layout=options.layout,
        ratio=options.ratio,
        logo_path=await _logo_file(profile, work),
        fonts_dir=get_settings().poster_fonts_dir,
        badge=str(copy.get("badge") or ""),
        source=str(copy.get("source") or ""),
        chart=copy.get("chart") or [],
        chart_unit=str(copy.get("chart_unit") or ""),
    )


async def compose_and_store(
    *,
    background: Path,
    post_id: str | None,
    copy: dict[str, str],
    options: PosterOptions,
    profile: dict[str, Any],
    background_asset_id: str | None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Render the poster in all formats, save them and record the asset."""

    work = Path(tempfile.mkdtemp(prefix="amy-poster-"))
    try:
        spec = await _poster_spec(copy, options, profile, work)

        def render() -> dict[str, Path]:
            with Image.open(background) as bg:
                bg.load()
                png = render_png(bg, spec)
                files = {
                    "png": save(png, work / "poster.png", "png"),
                    "jpg": save(png, work / "poster.jpg", "jpeg"),
                }
                svg_path = work / "poster.svg"
                svg_path.write_text(render_svg(bg, spec), encoding="utf-8")
                files["svg"] = svg_path
                return files

        files = await asyncio.to_thread(render)

        asset_id = str(uuid4())
        storage = get_storage()
        formats: dict[str, str] = {}
        for ext, path in files.items():
            key = _key(asset_id, ext)
            await storage.save(path, key, MIME[ext])
            formats[ext] = key

        asset = await get_store().add_asset(
            {
                "id": asset_id,
                "post_id": post_id,
                "asset_type": "poster",
                "storage_key": formats["png"],
                "mime_type": MIME["png"],
                "formats": formats,
                "width": spec.size[0],
                "height": spec.size[1],
                "background_asset_id": background_asset_id,
                "poster": {
                    "headline": spec.headline,
                    "subtitle": spec.subtitle,
                    "cta": spec.cta,
                    "layout": spec.layout,
                    "ratio": spec.ratio,
                    "style": options.style,
                    "badge": spec.badge,
                    "source": spec.source,
                    "chart": spec.chart,
                    "chart_unit": spec.chart_unit,
                    "template": options.template or "",
                    "background": options.background or "ai",
                },
                "concept": copy.get("image_brief", ""),
                "provider": "local",
                "created_at": time.time(),
                **(extra or {}),
            }
        )
        if post_id:
            await get_store().update_post(post_id, image_asset_id=asset_id)
        return asset
    finally:
        shutil.rmtree(work, ignore_errors=True)


async def _poster_text(
    post: dict[str, Any], profile: dict[str, Any], options: PosterOptions, progress: Progress
) -> dict[str, Any]:
    """Headline/subtitle/CTA/brief: the user's text, the model only for what is missing."""

    given = {f: str(getattr(options, f)).strip() for f in ("headline", "subtitle", "cta", "image_brief")
             if getattr(options, f) is not None and str(getattr(options, f)).strip()}
    needs_model = "headline" not in given or (options.background == "ai" and "image_brief" not in given)
    if needs_model:
        await progress("Writing the poster headline", 25)
        copy: dict[str, Any] = await content_service.poster_copy(post, profile)
    else:
        copy = {"headline": "", "subtitle": "", "cta": "", "image_brief": ""}
    copy.update(given)
    copy["badge"] = (options.badge or "").strip()
    copy["source"] = (options.source or "").strip()
    copy["chart"] = options.chart or []
    copy["chart_unit"] = (options.chart_unit or "").strip()
    if not copy["source"] and (copy["chart"] or options.template == "stat"):
        copy["source"] = "your data"  # numbers are always credited
    return copy


def poster_needs_model(options: PosterOptions) -> bool:
    """True when ``create_poster`` will call the content model for text."""

    options.normalized()
    has_headline = bool((options.headline or "").strip())
    has_brief = bool((options.image_brief or "").strip())
    return not has_headline or (options.background == "ai" and not has_brief)


def brand_background(primary: str, accent: str, size: tuple[int, int] = (1024, 1024)) -> Image.Image:
    """Soft diagonal gradient in the brand colours (no GPU, used by brand templates)."""

    from app.services.poster.poster_composer import rgb

    w, h = size
    small = Image.new("RGB", (64, 64))
    a, b = rgb(primary), rgb(accent)
    for y in range(64):
        for x in range(64):
            t = min(1.0, (x + y) / 126 * 0.35)
            small.putpixel((x, y), tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))
    return small.resize((w, h), Image.BICUBIC)


async def _non_ai_background(
    options: PosterOptions, profile: dict[str, Any], work: Path
) -> tuple[str | None, Path]:
    """(background asset id, local file) for "brand" or "photo" backgrounds."""

    if options.background == "photo":
        asset = await get_store().get_asset(str(options.background_asset_id or ""))
        usable = asset and asset.get("asset_type") in {"photo", "background"} and asset.get("storage_key")
        if not usable:
            raise ValueError("The uploaded photo was not found. Upload it again.")
        local = work / f"photo{Path(asset['storage_key']).suffix or '.png'}"
        local.write_bytes(await get_storage().read(asset["storage_key"]))
        return asset["id"], local
    primary, accent = brand_colors(profile)
    local = work / "brand.png"
    brand_background(primary, accent).save(local, "PNG")
    return None, local


MAX_PHOTO_BYTES = 8_000_000
MAX_PHOTO_SIDE = 2048


async def save_photo(data: bytes, post_id: str | None = None) -> dict[str, Any]:
    """Validate an uploaded photo, normalise it to JPEG and store it as a ``photo`` asset."""

    import io

    if len(data) > MAX_PHOTO_BYTES:
        raise ValueError("The photo is larger than 8 MB.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("Upload a JPG, PNG or WebP photo.")
            image.load()
            from PIL import ImageOps

            photo = ImageOps.exif_transpose(image).convert("RGB")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("The file is not a readable image.") from exc
    if min(photo.size) < 300:
        raise ValueError("The photo is too small (at least 300 px on each side).")
    photo.thumbnail((MAX_PHOTO_SIDE, MAX_PHOTO_SIDE), Image.LANCZOS)

    work = Path(tempfile.mkdtemp(prefix="amy-photo-"))
    try:
        path = work / "photo.jpg"
        photo.save(path, "JPEG", quality=90)  # re-encoded: no EXIF/GPS metadata is kept
        asset_id = str(uuid4())
        key = _key(asset_id, "jpg")
        await get_storage().save(path, key, MIME["jpg"])
        return await get_store().add_asset({
            "id": asset_id,
            "post_id": post_id,
            "asset_type": "photo",
            "storage_key": key,
            "mime_type": MIME["jpg"],
            "width": photo.width,
            "height": photo.height,
            "created_at": time.time(),
        })
    finally:
        shutil.rmtree(work, ignore_errors=True)


async def create_poster(
    post: dict[str, Any],
    profile: dict[str, Any],
    options: PosterOptions,
    progress: Progress = _no_progress,
) -> dict[str, Any]:
    """Full run: copy, background image (GPU), composition."""

    options.normalized()
    work = Path(tempfile.mkdtemp(prefix="amy-img-"))
    try:
        copy = await _poster_text(post, profile, options, progress)

        if options.background != "ai":
            await progress("Adding the headline, logo and brand colours", 80)
            background_id, local = await _non_ai_background(options, profile, work)
            return await compose_and_store(
                background=local,
                post_id=post.get("id"),
                copy=copy,
                options=options,
                profile=profile,
                background_asset_id=background_id,
            )

        prompt = build_image_prompt(
            copy["image_brief"],
            style=options.style,
            layout=options.layout,
            profile=profile,
            extra_negative=options.negative_prompt,
        )

        await progress("Painting the background image", 45)
        width, height = GENERATION_SIZES[options.ratio]

        async def painting(step: int, total: int) -> None:
            # 45 % -> 78 % while the sampler runs ("step 2 of 4").
            await progress(
                f"Painting the background image (step {step} of {total})",
                45 + int(33 * step / max(total, 1)),
            )
        result = await get_ai_manager().generate_image(
            prompt=prompt.positive,
            output_path=work / "background.png",
            options=ImageOptions(
                width=width,
                height=height,
                negative_prompt=prompt.negative,
                seed=options.seed,
                style=prompt.style,
                progress=painting,
                quality=options.quality,
            ),
        )

        background_id = str(uuid4())
        background_path = Path(result.file_path)
        ext = background_path.suffix.lstrip(".") or "png"
        background_key = _key(background_id, ext)
        await get_storage().save(background_path, background_key, result.mime_type)
        await get_store().add_asset(
            {
                "id": background_id,
                "post_id": post.get("id"),
                "asset_type": "background",
                "storage_key": background_key,
                "mime_type": result.mime_type,
                "image_prompt": prompt.positive,
                "negative_prompt": prompt.negative,
                "seed": result.seed,
                "width": result.width,
                "height": result.height,
                "created_at": time.time(),
            }
        )

        await progress("Adding the headline, logo and brand colours", 80)
        local_background = work / f"bg.{ext}"
        local_background.write_bytes(await get_storage().read(background_key))
        return await compose_and_store(
            background=local_background,
            post_id=post.get("id"),
            copy=copy,
            options=options,
            profile=profile,
            background_asset_id=background_id,
            extra={"image_prompt": prompt.positive, "seed": result.seed},
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)


async def edit_poster(
    poster: dict[str, Any],
    profile: dict[str, Any],
    instruction: str,
    strength: float = 0.55,
    progress: Progress = _no_progress,
) -> dict[str, Any]:
    """Image-to-image: change the picture ("make it evening", "add plants"), keep the texts.

    The whole picture is re-painted a little (``strength`` 0.3-0.8); there are
    no masks, so specific areas cannot be protected.
    """

    current = dict(poster.get("poster") or {})
    background_id = poster.get("background_asset_id")
    background = await get_store().get_asset(str(background_id)) if background_id else None
    if not background or not background.get("storage_key"):
        raise ValueError("This poster has no picture to edit (brand-colour background).")
    instruction = " ".join(str(instruction or "").split())[:300]
    if len(instruction) < 3:
        raise ValueError("Describe the change, e.g. \"make it an evening scene\".")

    options = PosterOptions(
        ratio=current.get("ratio") or "1:1",
        layout=current.get("layout") or "bottom_band",
        style=current.get("style") or "corporate",
        template=current.get("template") or None,
        background="ai",
    ).normalized()
    copy = {
        "headline": current.get("headline", ""),
        "subtitle": current.get("subtitle", ""),
        "cta": current.get("cta", ""),
        "image_brief": f"{instruction}, {poster.get('concept') or ''}",
        **{f: current.get(f) or ("" if f != "chart" else []) for f in EXTRA_FIELDS},
    }
    prompt = build_image_prompt(copy["image_brief"], style=options.style, layout=options.layout,
                                profile=profile)

    work = Path(tempfile.mkdtemp(prefix="amy-edit-"))
    try:
        source = work / f"source{Path(background['storage_key']).suffix or '.png'}"
        source.write_bytes(await get_storage().read(background["storage_key"]))

        async def painting(step: int, total: int) -> None:
            await progress(f"Changing the picture (step {step} of {total})",
                           30 + int(45 * step / max(total, 1)))

        await progress("Changing the picture", 30)
        width, height = GENERATION_SIZES[options.ratio]
        result = await get_ai_manager().generate_image(
            prompt=prompt.positive,
            output_path=work / "edited.png",
            options=ImageOptions(
                width=width, height=height, negative_prompt=prompt.negative, style=prompt.style,
                source_image=source, denoise=min(0.8, max(0.3, float(strength))), progress=painting,
            ),
        )
        new_id = str(uuid4())
        key = _key(new_id, "png")
        await get_storage().save(Path(result.file_path), key, MIME["png"])
        await get_store().add_asset({
            "id": new_id, "post_id": poster.get("post_id"), "asset_type": "background",
            "storage_key": key, "mime_type": MIME["png"], "image_prompt": prompt.positive,
            "negative_prompt": prompt.negative, "seed": result.seed, "width": result.width,
            "height": result.height, "edited_from": background_id, "created_at": time.time(),
        })
        await progress("Adding the headline, logo and brand colours", 85)
        local_background = work / "edited-local.png"
        local_background.write_bytes(await get_storage().read(key))
        return await compose_and_store(
            background=local_background,
            post_id=poster.get("post_id"),
            copy=copy,
            options=options,
            profile=profile,
            background_asset_id=new_id,
            extra={"image_prompt": prompt.positive, "seed": result.seed, "edit": instruction},
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _rerender_inputs(
    poster: dict[str, Any], changes: dict[str, Any]
) -> tuple[dict[str, Any], PosterOptions]:
    current = dict(poster.get("poster") or {})
    copy = {
        "headline": str(changes.get("headline", current.get("headline", "")) or ""),
        "subtitle": str(changes.get("subtitle", current.get("subtitle", "")) or ""),
        "cta": str(changes.get("cta", current.get("cta", "")) or ""),
        "image_brief": str(poster.get("concept") or ""),
        **{f: changes.get(f, current.get(f)) or ("" if f != "chart" else []) for f in EXTRA_FIELDS},
    }
    options = PosterOptions(
        ratio=changes.get("ratio") or current.get("ratio") or "1:1",
        layout=changes.get("layout") or current.get("layout") or "bottom_band",
        style=current.get("style") or "corporate",
        template=changes.get("template", current.get("template")) or None,
        background=current.get("background") or "ai",
    ).normalized()
    return copy, options


async def _reused_background(
    poster: dict[str, Any], options: PosterOptions, profile: dict[str, Any], work: Path
) -> tuple[str | None, Path]:
    """(background asset id, local file) of an existing poster; brand colours are redrawn."""

    background_id = poster.get("background_asset_id")
    background = await get_store().get_asset(str(background_id)) if background_id else None
    if options.background == "brand":
        return await _non_ai_background(options, profile, work)
    if not background or not background.get("storage_key"):
        raise ValueError("This image has no background to re-use. Generate a new image instead.")
    ext = Path(background["storage_key"]).suffix or ".png"
    local = work / f"bg{ext}"
    local.write_bytes(await get_storage().read(background["storage_key"]))
    return str(background_id), local


async def rerender_poster(
    poster: dict[str, Any],
    profile: dict[str, Any],
    changes: dict[str, Any],
) -> dict[str, Any]:
    """New text / layout / ratio on the existing background (CPU only, fast)."""

    copy, options = _rerender_inputs(poster, changes)
    work = Path(tempfile.mkdtemp(prefix="amy-rerender-"))
    try:
        background_id, local = await _reused_background(poster, options, profile, work)
        return await compose_and_store(
            background=local,
            post_id=poster.get("post_id"),
            copy=copy,
            options=options,
            profile=profile,
            background_asset_id=str(background_id) if background_id else None,
            extra={"image_prompt": poster.get("image_prompt"), "seed": poster.get("seed")},
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)


async def poster_copy_png(poster: dict[str, Any], profile: dict[str, Any], ratio: str) -> bytes:
    """The same poster at another size, as PNG bytes. Nothing is stored; the post keeps its poster."""

    copy, options = _rerender_inputs(poster, {"ratio": ratio})
    work = Path(tempfile.mkdtemp(prefix="amy-copy-"))
    try:
        _, local = await _reused_background(poster, options, profile, work)
        spec = await _poster_spec(copy, options, profile, work)

        def render() -> bytes:
            with Image.open(local) as bg:
                bg.load()
                path = save(render_png(bg, spec), work / "copy.png", "png")
                return path.read_bytes()

        return await asyncio.to_thread(render)
    finally:
        shutil.rmtree(work, ignore_errors=True)


async def create_carousel(
    post: dict[str, Any], profile: dict[str, Any], slides: list[dict[str, str]]
) -> dict[str, Any]:
    """Render carousel pages (PNG) + one PDF, store them, record a ``carousel`` asset."""

    if not slides:
        raise ValueError("A carousel needs at least one slide.")
    work = Path(tempfile.mkdtemp(prefix="amy-carousel-"))
    try:
        primary, accent = brand_colors(profile)
        spec = CarouselSpec(
            slides=slides,
            brand_name=company_name(profile),
            primary_color=primary,
            accent_color=accent,
            logo_path=await _logo_file(profile, work),
            fonts_dir=get_settings().poster_fonts_dir,
        )
        files = await asyncio.to_thread(render_carousel, spec, work / "out")

        asset_id = str(uuid4())
        storage = get_storage()
        pdf_key = _key(asset_id, "pdf")
        await storage.save(files["pdf"], pdf_key, MIME["pdf"])
        page_keys = []
        for i, path in enumerate(files["pages"], 1):
            key = f"workspaces/{current_workspace_id()}/images/{asset_id}-p{i}.png"
            await storage.save(path, key, MIME["png"])
            page_keys.append(key)
        return await get_store().add_asset(
            {
                "id": asset_id,
                "post_id": post.get("id"),
                "asset_type": "carousel",
                "storage_key": pdf_key,
                "mime_type": MIME["pdf"],
                "formats": {"pdf": pdf_key, "png": page_keys[0]},
                "page_keys": page_keys,
                "pages": len(page_keys),
                "slides": slides,
                "width": 1080,
                "height": 1350,
                "provider": "local",
                "created_at": time.time(),
            }
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)
