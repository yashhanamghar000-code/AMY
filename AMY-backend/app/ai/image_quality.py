"""
Cheap sanity check for generated images ("did the model paint a picture?").

A broken GPU/PyTorch setup or a wrong checkpoint can make SDXL return pure
colour noise, an all-black frame or a flat colour, while ComfyUI still
reports success. This check catches those cases before a poster is built:

* black   - almost every pixel is near black
* blank   - (almost) no variation at all, e.g. a flat grey or colour
* noise   - neighbouring pixels are unrelated to each other. Real photos and
            illustrations are smooth almost everywhere, so the correlation
            between a pixel and its neighbour is high (typically > 0.8);
            random noise sits near 0. The check runs at two scales so both
            per-pixel noise and blocky "latent" noise are caught.

Only Pillow is used (no numpy). It looks at small thumbnails, so it takes a
few milliseconds. It never judges taste or content, only "is this an image".
"""

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageStat

BLACK_MEAN = 10.0         # mean luminance (0-255) below this = black frame
BLANK_STDDEV = 3.0        # luminance standard deviation below this = flat
NOISE_CORRELATION = 0.35  # neighbour correlation below this = noise
SCALES = (256, 64)        # thumbnail sizes the noise check runs at


@dataclass(frozen=True)
class QualityReport:
    ok: bool
    reason: str = ""            # "black" | "blank" | "noise" | "" when ok
    mean: float = 0.0
    stddev: float = 0.0
    correlation: float = 1.0    # lowest neighbour correlation over the scales

    @property
    def message(self) -> str:
        return {
            "black": "The image model returned an almost black image.",
            "blank": "The image model returned an empty, single-colour image.",
            "noise": "The image model returned random noise instead of a picture.",
        }.get(self.reason, "")


def _neighbour_correlation(gray: Image.Image) -> float:
    """Pearson correlation of each pixel with its right and lower neighbour."""

    w, h = gray.size
    px = gray.tobytes()  # one byte per pixel ("L" mode)
    xs: list[int] = []
    ys: list[int] = []
    for y in range(h):
        row = y * w
        for x in range(w):
            v = px[row + x]
            if x + 1 < w:
                xs.append(v)
                ys.append(px[row + x + 1])
            if y + 1 < h:
                xs.append(v)
                ys.append(px[row + w + x])
    n = len(xs)
    if n < 2:
        return 1.0
    mx = sum(xs) / n
    my = sum(ys) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(xs, ys, strict=True))
    vx = sum((a - mx) ** 2 for a in xs)
    vy = sum((b - my) ** 2 for b in ys)
    if vx <= 0 or vy <= 0:
        return 1.0
    return cov / (vx * vy) ** 0.5


def assess(image: Image.Image) -> QualityReport:
    gray = image.convert("L")
    stat = ImageStat.Stat(gray)
    mean, stddev = stat.mean[0], stat.stddev[0]
    if mean < BLACK_MEAN and stddev < 12:
        return QualityReport(False, "black", mean, stddev)
    if stddev < BLANK_STDDEV:
        return QualityReport(False, "blank", mean, stddev)

    correlation = 1.0
    for size in SCALES:
        thumb = gray.copy()
        thumb.thumbnail((size, size), Image.BOX)
        correlation = min(correlation, _neighbour_correlation(thumb))
    if correlation < NOISE_CORRELATION:
        return QualityReport(False, "noise", mean, stddev, correlation)
    return QualityReport(True, "", mean, stddev, correlation)


def assess_file(path: str | Path) -> QualityReport:
    with Image.open(path) as image:
        image.load()
        return assess(image)
