"""Image conversion, contact sheet stitching, pixel diffing, and pin cropping."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat


_THUMB_SIZE = (180, 390)


def inspect_frame(
    image_path: Path,
    std_threshold: float = 2.0,
) -> tuple[bool, Image.Image, int, int]:
    """Single-decode frame inspection returning (is_blank, gray_thumb, width, height)."""
    with Image.open(image_path) as im:
        width, height = im.size
        gray = im.convert("L")
        left = int(width * 0.05)
        right = max(left + 1, int(width * 0.95))
        top = int(height * 0.12)
        bottom = max(top + 1, int(height * 0.90))
        interior = gray.crop((left, top, right, bottom))
        stddev = ImageStat.Stat(interior).stddev[0]
        thumb = gray.resize(_THUMB_SIZE, Image.Resampling.BILINEAR)
    return stddev < std_threshold, thumb, width, height


def is_likely_blank(image_path: Path, std_threshold: float = 2.0) -> bool:
    blank, _, _, _ = inspect_frame(image_path, std_threshold=std_threshold)
    return blank


def thumbs_differ_pct(thumb_a: Image.Image, thumb_b: Image.Image, threshold: int = 12) -> float:
    diff = ImageChops.difference(thumb_a, thumb_b)
    hist = diff.histogram()
    changed = sum(hist[threshold + 1 :])
    total = max(1, _THUMB_SIZE[0] * _THUMB_SIZE[1])
    return (changed / total) * 100.0


def frames_differ_pct(path_a: Path, path_b: Path, threshold: int = 12) -> float:
    with Image.open(path_a) as im_a, Image.open(path_b) as im_b:
        a = im_a.convert("L").resize(_THUMB_SIZE, Image.Resampling.BILINEAR)
        b = im_b.convert("L").resize(_THUMB_SIZE, Image.Resampling.BILINEAR)
    return thumbs_differ_pct(a, b, threshold=threshold)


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


VARIANT_BADGE_COLORS: dict[str, tuple[tuple[int, int, int], tuple[int, int, int]]] = {
    "light": ((226, 232, 240), (15, 23, 42)),
    "dark": ((51, 65, 85), (241, 245, 249)),
    "ax-l": ((254, 243, 199), (146, 64, 14)),
    "ax-xl": ((253, 230, 138), (120, 53, 15)),
    "ax-xxl": ((252, 211, 77), (120, 53, 15)),
    "dark-ax-xl": ((99, 102, 241), (255, 255, 255)),
}


def order_shots(shots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return shots ordered consistently by (screen, device, variant) preserving first-seen order."""
    screen_order: list[str] = []
    device_order: list[str] = []
    variant_order: list[str] = []
    for s in shots:
        if s["name"] not in screen_order:
            screen_order.append(s["name"])
        if s["device"] not in device_order:
            device_order.append(s["device"])
        if s["variant"] not in variant_order:
            variant_order.append(s["variant"])
    return sorted(
        shots,
        key=lambda s: (
            screen_order.index(s["name"]),
            device_order.index(s["device"]),
            variant_order.index(s["variant"]),
        ),
    )


def _sheet_placements(shots: list[dict[str, Any]]) -> tuple[list[tuple[int, int, dict[str, Any]]], int, int]:
    """Compute (row, col, shot) placements so sparse/appended rows align to (device, variant) columns."""
    screen_order: list[str] = []
    device_order: list[str] = []
    variant_order: list[str] = []
    for s in shots:
        if s["name"] not in screen_order:
            screen_order.append(s["name"])
        if s["device"] not in device_order:
            device_order.append(s["device"])
        if s["variant"] not in variant_order:
            variant_order.append(s["variant"])

    ordered = order_shots(shots)
    n_screens = len(screen_order)
    n_devices = len(device_order)
    n_variants = len(variant_order)

    if n_screens > 1 and 2 <= n_devices * n_variants <= 6:
        cols = n_devices * n_variants
        placements: list[tuple[int, int, dict[str, Any]]] = []
        for s in ordered:
            r = screen_order.index(s["name"])
            c = device_order.index(s["device"]) * n_variants + variant_order.index(s["variant"])
            placements.append((r, c, s))
        return placements, n_screens, cols

    if 2 <= n_variants <= 6:
        cols = min(n_variants, len(ordered))
    else:
        cols = min(4, len(ordered))
    cols = max(1, cols)
    placements = [(idx // cols, idx % cols, s) for idx, s in enumerate(ordered)]
    rows = math.ceil(len(ordered) / cols)
    return placements, rows, cols


def build_contact_sheet(
    shots: list[dict[str, Any]],
    run_dir: Path,
    cell_width: int = 420,
    filename: str = "sheet.jpg",
) -> str:
    if not shots:
        return ""
    if len(shots) == 1:
        return shots[0]["image"]

    available = [s for s in shots if (run_dir / s["image"]).is_file()]
    if not available:
        return ""

    placements, rows, cols = _sheet_placements(available)
    loaded: list[tuple[int, int, dict[str, Any], Image.Image]] = []
    for r, c, shot in placements:
        with Image.open(run_dir / shot["image"]) as im:
            rgb = im.convert("RGB")
            ratio = cell_width / max(rgb.width, 1)
            resized = rgb.resize(
                (cell_width, max(1, int(rgb.height * ratio))),
                Image.Resampling.LANCZOS,
            )
            loaded.append((r, c, shot, resized))

    pad = 16
    header = 44
    cell_h = max(im.height for _, _, _, im in loaded)
    title_font = _load_label_font(16)
    badge_font = _load_label_font(13)

    total_w = pad + cols * (cell_width + pad)
    total_h = pad + rows * (header + cell_h + pad)
    sheet = Image.new("RGB", (total_w, total_h), (15, 17, 21))
    draw = ImageDraw.Draw(sheet)

    for r, c, shot, im in loaded:
        x = pad + c * (cell_width + pad)
        y = pad + r * (header + cell_h + pad)
        right_cursor = x + cell_width

        variant = str(shot.get("variant", ""))
        badge_text = variant.upper()
        bg_col, fg_col = VARIANT_BADGE_COLORS.get(variant, ((71, 85, 105), (248, 250, 252)))
        bbox = draw.textbbox((0, 0), badge_text, font=badge_font)
        bw = (bbox[2] - bbox[0]) + 14
        bh = 22
        bx = right_cursor - bw
        by = y + 10
        draw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=6, fill=bg_col)
        draw.text((bx + 7, by + 3), badge_text, fill=fg_col, font=badge_font)
        right_cursor = bx - 6

        diff_pct = shot.get("diff_pct")
        if isinstance(diff_pct, (int, float)):
            diff_text = f"Δ{diff_pct:.1f}%"
            changed = diff_pct > 0.05
            d_bg = (127, 29, 29) if changed else (30, 41, 59)
            d_fg = (254, 202, 202) if changed else (148, 163, 184)
            dbbox = draw.textbbox((0, 0), diff_text, font=badge_font)
            dw = (dbbox[2] - dbbox[0]) + 12
            dx = right_cursor - dw
            draw.rounded_rectangle((dx, by, dx + dw, by + bh), radius=6, fill=d_bg)
            draw.text((dx + 6, by + 3), diff_text, fill=d_fg, font=badge_font)
            right_cursor = dx - 6

        title = f"{shot['name']} · {shot['device']}"
        avail_w = max(80, right_cursor - x - 4)
        max_chars = max(10, int(avail_w / 9))
        if len(title) > max_chars:
            title = title[: max_chars - 1] + "…"
        draw.text((x + 2, y + 12), title, fill=(238, 241, 246), font=title_font)

        sheet.paste(im, (x, y + header))

    out_path = run_dir / "images" / filename
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="JPEG", quality=84, optimize=True)
    return f"images/{filename}"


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

        w, h = cur.size
        mask_top = int(h * 0.06)

        gray = ImageChops.difference(cur, base).convert("L")
        if mask_top > 0:
            ImageDraw.Draw(gray).rectangle((0, 0, w - 1, mask_top - 1), fill=0)

        mask = gray.point(lambda p: 255 if p > threshold else 0)
        changed = mask.histogram()[255]
        total = max(1, w * (h - mask_top))

        pct = round((changed / total) * 100.0, 2)
        if pct > 0.05:
            tinted = Image.blend(cur, Image.new("RGB", cur.size, (245, 0, 0)), 0.6)
            highlight = Image.composite(tinted, cur, mask)
            diff_out_path.parent.mkdir(parents=True, exist_ok=True)
            if diff_out_path.suffix.lower() in {".jpg", ".jpeg"}:
                highlight.save(diff_out_path, format="JPEG", quality=82, optimize=True)
            else:
                highlight.save(diff_out_path, format="PNG", optimize=True)
        return pct


def describe_region(x_norm: float, y_norm: float) -> str:
    """Return a coarse screen region hint (e.g. 'top-left', 'center', 'bottom-right')."""
    x = max(0.0, min(1.0, x_norm))
    y = max(0.0, min(1.0, y_norm))
    vert = "top" if y < 0.25 else ("bottom" if y > 0.75 else "middle")
    horiz = "left" if x < 0.35 else ("right" if x > 0.65 else "center")
    if vert == "middle" and horiz == "center":
        return "center"
    if horiz == "center":
        return vert
    return f"{vert}-{horiz}"


def crop_pin_patch(
    image_path: Path,
    x_norm: float,
    y_norm: float,
    out_path: Path,
    size: int = 480,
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
        r = 16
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
    pad: int | None = None,
) -> Path:
    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        resolved_pad = pad if pad is not None else max(96, int(min(w, h) * 0.08))
        rx0 = int(max(0.0, min(1.0, float(rect["x"]))) * w)
        ry0 = int(max(0.0, min(1.0, float(rect["y"]))) * h)
        rx1 = int(max(0.0, min(1.0, float(rect["x"]) + float(rect["w"]))) * w)
        ry1 = int(max(0.0, min(1.0, float(rect["y"]) + float(rect["h"]))) * h)
        if rx1 <= rx0:
            rx1 = min(w, rx0 + 1)
        if ry1 <= ry0:
            ry1 = min(h, ry0 + 1)

        left = max(0, rx0 - resolved_pad)
        top = max(0, ry0 - resolved_pad)
        right = min(w, rx1 + resolved_pad)
        bottom = min(h, ry1 + resolved_pad)

        patch = rgb.crop((left, top, right, bottom))
        draw = ImageDraw.Draw(patch)
        x0, y0, x1, y1 = rx0 - left, ry0 - top, rx1 - left, ry1 - top
        draw.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), outline=(255, 255, 255), width=2)
        draw.rectangle((x0, y0, x1, y1), outline=(239, 68, 68), width=4)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        patch.save(out_path, format="PNG", optimize=True)
    return out_path


def build_crops_sheet(
    crop_entries: list[dict[str, Any]],
    out_path: Path,
    cell_width: int = 560,
    max_cell_height: int = 440,
) -> Path | None:
    """Stitch multiple feedback crops into a single labeled contact sheet for 1-read agent inspection."""
    valid = [e for e in crop_entries if e.get("crop_path") and Path(e["crop_path"]).is_file()]
    if len(valid) < 2:
        return None

    loaded: list[tuple[dict[str, Any], Image.Image]] = []
    for entry in valid:
        with Image.open(entry["crop_path"]) as im:
            rgb = im.convert("RGB")
            scale = min(1.0, cell_width / max(rgb.width, 1), max_cell_height / max(rgb.height, 1))
            if scale < 1.0:
                rgb = rgb.resize(
                    (max(1, int(rgb.width * scale)), max(1, int(rgb.height * scale))),
                    Image.Resampling.LANCZOS,
                )
            loaded.append((entry, rgb))

    cols = 2
    rows = math.ceil(len(loaded) / cols)
    pad = 16
    header_h = 56
    inner_pad = 10
    row_heights: list[int] = []
    for r in range(rows):
        row_items = loaded[r * cols : (r + 1) * cols]
        row_heights.append(max(im.height for _, im in row_items) + inner_pad * 2)

    total_w = pad + cols * (cell_width + pad)
    total_h = pad + sum(header_h + rh + pad for rh in row_heights)
    sheet = Image.new("RGB", (total_w, total_h), (15, 17, 21))
    draw = ImageDraw.Draw(sheet)
    title_font = _load_label_font(15)
    sub_font = _load_label_font(13)
    badge_font = _load_label_font(12)

    y_cursor = pad
    for r in range(rows):
        rh = row_heights[r]
        for c in range(cols):
            idx = r * cols + c
            if idx >= len(loaded):
                break
            entry, im = loaded[idx]
            x = pad + c * (cell_width + pad)
            y = y_cursor
            card_bottom = y + header_h + rh

            draw.rounded_rectangle(
                (x, y, x + cell_width, card_bottom),
                radius=10,
                fill=(24, 28, 36),
                outline=(44, 52, 68),
                width=1,
            )

            tag = str(entry.get("tag", "fix")).lower()
            id_text = f"#{entry.get('id', '?')}"
            id_bg = (185, 28, 28) if tag == "fix" else (29, 78, 216)
            id_bbox = draw.textbbox((0, 0), id_text, font=badge_font)
            id_w = (id_bbox[2] - id_bbox[0]) + 14
            draw.rounded_rectangle((x + 10, y + 8, x + 10 + id_w, y + 28), radius=6, fill=id_bg)
            draw.text((x + 17, y + 11), id_text, fill=(255, 255, 255), font=badge_font)

            right_cursor = x + cell_width - 10
            region = str(entry.get("region", ""))
            if region:
                reg_bbox = draw.textbbox((0, 0), region, font=badge_font)
                reg_w = (reg_bbox[2] - reg_bbox[0]) + 12
                rx = right_cursor - reg_w
                draw.rounded_rectangle(
                    (rx, y + 8, right_cursor, y + 28),
                    radius=6,
                    fill=(38, 46, 62),
                )
                draw.text((rx + 6, y + 11), region, fill=(203, 213, 225), font=badge_font)
                right_cursor = rx - 6

            shot_label = str(entry.get("shot_id", ""))
            avail_w = max(80, right_cursor - (x + 18 + id_w))
            max_chars = max(12, int(avail_w / 8.5))
            if len(shot_label) > max_chars:
                shot_label = shot_label[: max_chars - 1] + "…"
            draw.text((x + 18 + id_w, y + 10), shot_label, fill=(238, 241, 246), font=title_font)

            note = " ".join(str(entry.get("note", "")).split())
            note_max = max(20, int((cell_width - 24) / 7.5))
            if len(note) > note_max:
                note = note[: note_max - 1] + "…"
            draw.text((x + 10, y + 34), note, fill=(148, 163, 184), font=sub_font)

            paste_x = x + (cell_width - im.width) // 2
            paste_y = y + header_h + (rh - im.height) // 2
            sheet.paste(im, (paste_x, paste_y))

        y_cursor += header_h + rh + pad

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="JPEG", quality=86, optimize=True)
    return out_path
