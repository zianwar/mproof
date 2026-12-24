from pathlib import Path

from PIL import Image

from mproof.imaging import (
    _sheet_placements,
    build_contact_sheet,
    build_crops_sheet,
    compute_diff,
    convert_shot,
    crop_pin_patch,
    crop_rect_patch,
    describe_region,
    frames_differ_pct,
    inspect_frame,
    is_likely_blank,
    thumbs_differ_pct,
)


def _make_png(path: Path, color: tuple[int, int, int], size: tuple[int, int] = (200, 400)) -> Path:
    im = Image.new("RGB", size, color)
    im.save(path, format="PNG")
    return path


def test_convert_shot_jpeg_and_lossless(tmp_path: Path) -> None:
    src = _make_png(tmp_path / "src.png", (10, 120, 80))
    out_jpg = tmp_path / "out.jpg"
    w, h, n = convert_shot(src, out_jpg, lossless=False)
    assert (w, h) == (200, 400)
    assert n > 0
    assert out_jpg.is_file()
    assert not src.exists()

    src2 = _make_png(tmp_path / "src2.png", (10, 120, 80))
    out_png = tmp_path / "out.png"
    w2, h2, n2 = convert_shot(src2, out_png, lossless=True)
    assert (w2, h2) == (200, 400)
    assert n2 > 0
    assert out_png.is_file()


def test_build_contact_sheet_single_and_multi(tmp_path: Path) -> None:
    img_dir = tmp_path / "images"
    img_dir.mkdir()
    _make_png(img_dir / "a.png", (20, 40, 80))
    shots = [{"id": "a", "name": "home", "device": "Sim A", "variant": "light", "image": "images/a.png"}]
    assert build_contact_sheet(shots, tmp_path) == "images/a.png"

    # 2 screens x 2 devices x 2 variants -> aligned 4-column grid (1 screen per row)
    shots = []
    for dev in ("Sim A", "Sim B"):
        for scr in ("home", "settings"):
            for var in ("light", "dark"):
                fn = f"{scr}-{dev.lower().replace(' ', '')}-{var}.png"
                _make_png(img_dir / fn, (80, 40, 20), size=(120, 240))
                shots.append({
                    "id": fn[:-4],
                    "name": scr,
                    "device": dev,
                    "variant": var,
                    "image": f"images/{fn}",
                })
    sheet_rel = build_contact_sheet(shots, tmp_path, cell_width=150)
    assert sheet_rel == "images/sheet.jpg"
    sheet_path = tmp_path / sheet_rel
    assert sheet_path.is_file()
    with Image.open(sheet_path) as im:
        # 4 cols * 150 + 5 * 16 = 680 wide; 2 rows * (44 + 300) + 3 * 16 = 736 tall
        assert im.size == (680, 736)

    # Sparse appended row for Sim B light must align to column 2 (under Sim B light), not column 0
    _make_png(img_dir / "snap.png", (40, 90, 40), size=(120, 240))
    shots.append({
        "id": "snap-simb-light",
        "name": "current-snap",
        "device": "Sim B",
        "variant": "light",
        "image": "images/snap.png",
        "diff_pct": 1.2,
    })
    placements, rows, cols = _sheet_placements(shots)
    assert (rows, cols) == (3, 4)
    snap_pos = next((r, c) for r, c, s in placements if s["id"] == "snap-simb-light")
    assert snap_pos == (2, 2)
    # Also ensure diff_pct tile renders cleanly without error
    assert build_contact_sheet(shots, tmp_path, cell_width=150) == "images/sheet.jpg"
    # Custom filename (used for changed_sheet.jpg)
    assert build_contact_sheet(shots[:2], tmp_path, cell_width=150, filename="changed_sheet.jpg") == "images/changed_sheet.jpg"
    assert (tmp_path / "images" / "changed_sheet.jpg").is_file()


def test_compute_diff_masks_status_bar_and_detects_change(tmp_path: Path) -> None:
    base = _make_png(tmp_path / "base.png", (20, 20, 20))
    same_body = Image.new("RGB", (200, 400), (20, 20, 20))
    # Change only top 5% (status bar area)
    for y in range(15):
        for x in range(200):
            same_body.putpixel((x, y), (255, 255, 255))
    cur_same = tmp_path / "cur_same.png"
    same_body.save(cur_same, format="PNG")
    assert compute_diff(cur_same, base, tmp_path / "diff_none.png") == 0.0
    assert not (tmp_path / "diff_none.png").exists()

    changed = _make_png(tmp_path / "changed.png", (200, 20, 20))
    diff_out = tmp_path / "diff_yes.png"
    pct = compute_diff(changed, base, diff_out)
    assert pct > 90.0
    assert diff_out.is_file()


def test_is_likely_blank(tmp_path: Path) -> None:
    blank = _make_png(tmp_path / "blank.png", (255, 255, 255))
    assert is_likely_blank(blank) is True

    populated = _make_png(tmp_path / "populated.png", (255, 255, 255))
    with Image.open(populated) as im:
        for y in range(100, 220):
            for x in range(40, 160):
                im.putpixel((x, y), (20, 150, 100))
        im.save(populated, format="PNG")
    assert is_likely_blank(populated) is False


def test_frames_differ_pct(tmp_path: Path) -> None:
    a = _make_png(tmp_path / "a.png", (30, 30, 30))
    b = _make_png(tmp_path / "b.png", (30, 30, 30))
    c = _make_png(tmp_path / "c.png", (220, 40, 40))
    assert frames_differ_pct(a, b) == 0.0
    assert frames_differ_pct(a, c) > 95.0


def test_inspect_frame_and_thumbs_differ_pct(tmp_path: Path) -> None:
    a = _make_png(tmp_path / "a.png", (255, 255, 255), size=(300, 600))
    # Simulate a pure-white splash with a small status-bar mark in top 8%
    splash = Image.new("RGB", (300, 600), (255, 255, 255))
    for y in range(20, 40):
        for x in range(100, 200):
            splash.putpixel((x, y), (0, 0, 0))
    s_path = tmp_path / "splash.png"
    splash.save(s_path, format="PNG")
    blank, thumb_a, w, h = inspect_frame(s_path)
    assert blank is True
    assert (w, h) == (300, 600)

    b = _make_png(tmp_path / "b.png", (20, 120, 80), size=(300, 600))
    blank_a, ta, _, _ = inspect_frame(a)
    blank_b, tb, _, _ = inspect_frame(b)
    assert blank_a is True and blank_b is True
    assert thumbs_differ_pct(ta, tb) > 95.0
    assert thumbs_differ_pct(ta, thumb_a) < 2.0


def test_compute_diff_jpeg_output(tmp_path: Path) -> None:
    base = _make_png(tmp_path / "base.png", (20, 20, 20))
    changed = _make_png(tmp_path / "changed.png", (200, 20, 20))
    diff_jpg = tmp_path / "diff_yes.jpg"
    pct = compute_diff(changed, base, diff_jpg)
    assert pct > 90.0
    assert diff_jpg.is_file()
    with Image.open(diff_jpg) as im:
        assert im.format == "JPEG"


def test_crop_pin_patch(tmp_path: Path) -> None:
    src = _make_png(tmp_path / "src.png", (30, 60, 90), size=(600, 900))
    out = tmp_path / "crops" / "c1.png"
    crop_pin_patch(src, 0.5, 0.5, out, size=200)
    assert out.is_file()
    with Image.open(out) as im:
        assert im.size == (200, 200)


def test_crop_rect_patch(tmp_path: Path) -> None:
    src = _make_png(tmp_path / "src.png", (30, 60, 90), size=(600, 900))
    out = tmp_path / "crops" / "r1.png"
    crop_rect_patch(src, {"x": 0.2, "y": 0.2, "w": 0.3, "h": 0.2}, out, pad=20)
    assert out.is_file()
    with Image.open(out) as im:
        assert im.size == (220, 220)

    # Default scale-aware padding expands surrounding context on large 3x screenshots
    src3x = _make_png(tmp_path / "src3x.png", (30, 60, 90), size=(1200, 2600))
    out3x = tmp_path / "crops" / "r3x.png"
    crop_rect_patch(src3x, {"x": 0.4, "y": 0.4, "w": 0.2, "h": 0.05}, out3x)
    with Image.open(out3x) as im:
        # 240 + 2*96 = 432 wide, 130 + 2*96 = 322 tall
        assert im.size == (432, 322)


def test_describe_region_and_build_crops_sheet(tmp_path: Path) -> None:
    assert describe_region(0.15, 0.08) == "top-left"
    assert describe_region(0.75, 0.08) == "top-right"
    assert describe_region(0.5, 0.5) == "center"
    assert describe_region(0.5, 0.9) == "bottom"

    c1 = _make_png(tmp_path / "c1.png", (40, 80, 120), size=(300, 140))
    c2 = _make_png(tmp_path / "c2.png", (120, 60, 40), size=(260, 180))
    entries = [
        {"id": "c1", "tag": "fix", "shot_id": "home-18pro-light", "note": "Remove pill", "region": "top-left", "crop_path": str(c1)},
        {"id": "c2", "tag": "polish", "shot_id": "paywall-18pro-light", "note": "Tighten spacing", "region": "bottom", "crop_path": str(c2)},
    ]
    sheet = build_crops_sheet(entries, tmp_path / "crops_sheet.jpg")
    assert sheet is not None and sheet.is_file()
    assert build_crops_sheet(entries[:1], tmp_path / "single.jpg") is None
