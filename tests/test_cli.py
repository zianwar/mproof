import json
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from mproof.cli import main
from mproof.html_bundle import write_html_bundle


def test_extract_feedback_with_crop(tmp_path: Path, capsys) -> None:
    run_dir = tmp_path / "run1"
    img_dir = run_dir / "images"
    img_dir.mkdir(parents=True)
    Image.new("RGB", (500, 1000), (40, 80, 120)).save(img_dir / "s1.jpg", format="JPEG")

    manifest = {
        "run_id": "run1",
        "scale": "quick",
        "sheet": "images/s1.jpg",
        "shots": [
            {
                "id": "s1",
                "name": "home",
                "device": "Sim",
                "variant": "light",
                "image": "images/s1.jpg",
                "width": 500,
                "height": 1000,
                "bytes": 1000,
            }
        ],
    }
    feedback = {
        "run_id": "run1",
        "comments": [
            {
                "id": "c1",
                "shot_id": "s1",
                "x": 0.5,
                "y": 0.4,
                "tag": "fix",
                "note": "Check padding",
                "status": "open",
            },
            {
                "id": "c3",
                "shot_id": "s1",
                "x": None,
                "y": None,
                "rect": {"x": 0.1, "y": 0.2, "w": 0.4, "h": 0.2},
                "tag": "polish",
                "note": "Tighten card spacing",
                "status": "open",
            },
            {
                "id": "c2",
                "shot_id": "s1",
                "x": 0.2,
                "y": 0.2,
                "tag": "polish",
                "note": "Already fixed",
                "status": "resolved",
            },
        ],
    }
    html_path = write_html_bundle(run_dir, manifest, feedback)

    try:
        main(["extract", str(html_path), "--feedback", "--crop"])
    except SystemExit as exc:
        assert exc.code == 0

    out = json.loads(capsys.readouterr().out)
    assert len(out["comments"]) == 2
    assert [c["id"] for c in out["comments"]] == ["c1", "c3"]
    assert Path(out["comments"][0]["crop_path"]).is_file()
    assert Path(out["comments"][1]["crop_path"]).is_file()


def test_publish_invokes_cf_r2_objects_put_with_content_type(tmp_path: Path, capsys) -> None:
    run_dir = tmp_path / "run2"
    img_dir = run_dir / "images"
    crops_dir = img_dir / "crops"
    crops_dir.mkdir(parents=True)
    Image.new("RGB", (100, 100), (10, 20, 30)).save(img_dir / "s1.jpg", format="JPEG")
    Image.new("RGB", (50, 50), (200, 10, 10)).save(crops_dir / "c1-s1.png", format="PNG")
    write_html_bundle(
        run_dir,
        {"run_id": "run2", "scale": "quick", "sheet": "images/s1.jpg", "shots": []},
    )

    calls: list[list[str]] = []

    def fake_run(cmd, capture_output, text):
        calls.append(cmd)
        class R:
            returncode = 0
            stdout = ""
            stderr = ""
        return R()

    with patch("mproof.publish.subprocess.run", side_effect=fake_run):
        try:
            main([
                "publish",
                str(run_dir),
                "--bucket",
                "my-bucket",
                "--public-url",
                "https://proof.example.com",
                "--prefix",
                "ios",
            ])
        except SystemExit as exc:
            assert exc.code == 0

    out = json.loads(capsys.readouterr().out)
    assert out["url"] == "https://proof.example.com/ios/run2/index.html"
    assert out["uploaded"] == 2
    assert all(c[:4] == ["cf", "r2", "objects", "put"] for c in calls)
    assert all("--bucket-name" in c and "my-bucket" in c for c in calls)
    assert all("--content-type" in c for c in calls)


def test_publish_ui_uploads_static_bundle(capsys) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd, capture_output, text):
        calls.append(cmd)
        class R:
            returncode = 0
            stdout = ""
            stderr = ""
        return R()

    with patch("mproof.publish.subprocess.run", side_effect=fake_run):
        try:
            main([
                "publish-ui",
                "--bucket",
                "my-proofs",
                "--public-url",
                "https://proofs.example.com",
            ])
        except SystemExit as exc:
            assert exc.code == 0

    out = json.loads(capsys.readouterr().out)
    assert out["ui_url"] == "https://proofs.example.com/ui/latest"
    assert out["uploaded"] == 2
    assert out["files"] == ["ui/latest/mproof.css", "ui/latest/mproof.js"]
    assert out["purged"] is True
    put_calls = [c for c in calls if c[:4] == ["cf", "r2", "objects", "put"]]
    purge_calls = [c for c in calls if c[:3] == ["cf", "cache", "purge"]]
    assert len(put_calls) == 2
    assert len(purge_calls) == 1
    assert "--zone" in purge_calls[0] and "example.com" in purge_calls[0]
