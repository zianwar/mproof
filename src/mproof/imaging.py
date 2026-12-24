"""Image conversion, contact sheet stitching, pixel diffing, and pin cropping."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat


def is_likely_blank(image_path: Path, std_threshold: float = 2.0) -> bool:
    with Image.open(image_path) as im:
        gray = im.convert("L")
        w, h = gray.size
        top = int(h * 0.08)
        bottom = max(top + 1, int(h * 0.95))
        interior = gray.crop((0, top, w, bottom))
        stddev = ImageStat.Stat(interior).stddev[0]
    return stddev < std_threshold


def frames_differ_pct(path_a: Path, path_b: Path, threshold: int = 12) -> float:
    with Image.open(path_a) as im_a, Image.open(path_b) as im_b:
        a = im_a.convert("L").resize((180, 390), Image.Resampling.BILINEAR)
        b = im_b.convert("L").resize((180, 390), Image.Resampling.BILINEAR)
        diff = ImageChops.difference(a, b)
        hist = diff.histogram()
        changed = sum(hist[threshold + 1 :])
        total = max(1, 180 * 390)
    return (changed / total) * 100.0


def _load_label_font(size: int = 18) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def convert_shot(png_path: Path, out_path: Path, lossless: bool = False) -> tuple[int, int, int]:
    with Image.open(png_path) as im:
        width, height = im.size
        if lossless:
            im.save(out_path, format="PNG", optimize=True)
        else:
            im.convert("RGB").save(out_path, format="JPEG", quality=88, optimize=True)
    if png_path != out_path and png_path.exists():
        png_path.unlink()
    return width, height, out_path.stat().st_size


def build_contact_sheet(
    shots: list[dict[str, Any]],
    run_dir: Path,
    cell_width: int = 420,
) -> str:
    if not shots:
        return ""
    if len(shots) == 1:
        return shots[0]["image"]

    loaded: list[tuple[str, Image.Image]] = []
    for shot in shots:
        img_path = run_dir / shot["image"]
        if not img_path.is_file():
            continue
        with Image.open(img_path) as im:
            rgb = im.convert("RGB")
            ratio = cell_width / max(rgb.width, 1)
            resized = rgb.resize(
                (cell_width, max(1, int(rgb.height * ratio))),
                Image.Resampling.LANCZOS,
            )
            label = f"{shot['name']} · {shot['device']} · {shot['variant']}"
            loaded.append((label, resized))

    if not loaded:
        return ""

    cols = min(4, len(loaded))
    rows = math.ceil(len(loaded) / cols)
    pad = 16
    header = 38
    cell_h = max(im.height for _, im in loaded)
    font = _load_label_font(18)

    total_w = pad + cols * (cell_width + pad)
    total_h = pad + rows * (header + cell_h + pad)
    sheet = Image.new("RGB", (total_w, total_h), (20, 22, 26))
    draw = ImageDraw.Draw(sheet)

    for idx, (label, im) in enumerate(loaded):
        r = idx // cols
        c = idx % cols
        x = pad + c * (cell_width + pad)
        y = pad + r * (header + cell_h + pad)
        draw.text((x + 4, y + 8), label[:46], fill=(235, 240, 245), font=font)
        sheet.paste(im, (x, y + header))

    out_path = run_dir / "images" / "sheet.jpg"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="JPEG", quality=82, optimize=True)
    return "images/sheet.jpg"


def compute_diff(
    current_path: Path,
    baseline_path: Path,
    diff_out_path: Path,
    threshold: int = 12,
) -> float:
    with Image.open(current_path) as cur_im, Image.open(baseline_path) as base_im:
        cur = cur_im.convert("RGB")
        base = base_im.convert("RGB")
        if base.size != cur.size:
            base = base.resize(cur.size, Image.Resampling.LANCZOS)

        diff = ImageChops.difference(cur, base)
        w, h = cur.size
        mask_top = int(h * 0.06)

        gray = diff.convert("L")
        pixels = gray.load()
        changed = 0
        total = max(1, w * (h - mask_top))

        highlight = cur.copy()
        h_pix = highlight.load()

        for y in range(mask_top, h):
            for x in range(w):
                if pixels[x, y] > threshold:
                    changed += 1
                    r, g, b = h_pix[x, y]
                    h_pix[x, y] = (min(255, int(r * 0.4 + 245 * 0.6)), int(g * 0.35), int(b * 0.35))

        pct = round((changed / total) * 100.0, 2)
        if pct > 0.05:
            diff_out_path.parent.mkdir(parents=True, exist_ok=True)
            highlight.save(diff_out_path, format="PNG", optimize=True)
        return pct


def crop_pin_patch(
    image_path: Path,
    x_norm: float,
    y_norm: float,
    out_path: Path,
    size: int = 360,
) -> Path:
    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        cx = int(max(0.0, min(1.0, x_norm)) * w)
        cy = int(max(0.0, min(1.0, y_norm)) * h)

        half = size // 2
        left = max(0, min(cx - half, max(0, w - size)))
        top = max(0, min(cy - half, max(0, h - size)))
        right = min(w, left + size)
        bottom = min(h, top + size)

        patch = rgb.crop((left, top, right, bottom))
        draw = ImageDraw.Draw(patch)
        px = cx - left
        py = cy - top
        r = 14
        draw.ellipse((px - r, py - r, px + r, py + r), outline=(239, 68, 68), width=3)
        draw.line((px - r - 6, py, px - 5, py), fill=(239, 68, 68), width=2)
        draw.line((px + 5, py, px + r + 6, py), fill=(239, 68, 68), width=2)
        draw.line((px, py - r - 6, px, py - 5), fill=(239, 68, 68), width=2)
        draw.line((px, py + 5, px, py + r + 6), fill=(239, 68, 68), width=2)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        patch.save(out_path, format="PNG", optimize=True)
    return out_path


def crop_rect_patch(
    image_path: Path,
    rect: dict[str, float],
    out_path: Path,
    pad: int = 40,
) -> Path:
    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        rx0 = int(max(0.0, min(1.0, float(rect["x"]))) * w)
        ry0 = int(max(0.0, min(1.0, float(rect["y"]))) * h)
        rx1 = int(max(0.0, min(1.0, float(rect["x"]) + float(rect["w"]))) * w)
        ry1 = int(max(0.0, min(1.0, float(rect["y"]) + float(rect["h"]))) * h)
        if rx1 <= rx0:
            rx1 = min(w, rx0 + 1)
        if ry1 <= ry0:
            ry1 = min(h, ry0 + 1)

        left = max(0, rx0 - pad)
        top = max(0, ry0 - pad)
        right = min(w, rx1 + pad)
        bottom = min(h, ry1 + pad)

        patch = rgb.crop((left, top, right, bottom))
        draw = ImageDraw.Draw(patch)
        x0, y0, x1, y1 = rx0 - left, ry0 - top, rx1 - left, ry1 - top
        draw.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), outline=(255, 255, 255), width=2)
        draw.rectangle((x0, y0, x1, y1), outline=(239, 68, 68), width=4)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        patch.save(out_path, format="PNG", optimize=True)
    return out_path
