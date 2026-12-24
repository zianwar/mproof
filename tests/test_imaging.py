from pathlib import Path

from PIL import Image

from mproof.imaging import (
    build_contact_sheet,
    compute_diff,
    convert_shot,
    crop_pin_patch,
    crop_rect_patch,
    frames_differ_pct,
    is_likely_blank,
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
    shots = [{"id": "a", "name": "home", "device": "Sim", "variant": "light", "image": "images/a.png"}]
    assert build_contact_sheet(shots, tmp_path) == "images/a.png"

    _make_png(img_dir / "b.png", (80, 40, 20))
    shots.append({"id": "b", "name": "home", "device": "Sim", "variant": "dark", "image": "images/b.png"})
    sheet_rel = build_contact_sheet(shots, tmp_path, cell_width=180)
    assert sheet_rel == "images/sheet.jpg"
    assert (tmp_path / sheet_rel).is_file()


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
