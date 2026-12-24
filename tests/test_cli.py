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
                "args": ["--demo-seed"],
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
                "id": "c4",
                "shot_id": "s1",
                "x": None,
                "y": None,
                "rect": None,
                "tag": "polish",
                "note": "Revise copy overall",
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
    assert len(out["comments"]) == 3
    assert [c["id"] for c in out["comments"]] == ["c1", "c3", "c4"]
    assert Path(out["comments"][0]["crop_path"]).is_file()
    assert out["comments"][0]["region"] == "center"
    assert Path(out["comments"][1]["crop_path"]).is_file()
    assert "x" not in out["comments"][1]
    assert out["comments"][1]["region"] == "middle-left"
    # Shot-level comment includes image_path and strips nulls
    assert Path(out["comments"][2]["image_path"]).is_file()
    assert "crop_path" not in out["comments"][2]
    assert "rect" not in out["comments"][2]
    # Multi-crop generates a single labeled crops_sheet + shot_specs for baseline re-capture
    assert Path(out["crops_sheet"]).is_file()
    assert out["shot_specs"] == {"home": ["--demo-seed"]}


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
    assert out["uploaded"] >= 10
    assert "ui/latest/mproof.css" in out["files"]
    assert "ui/latest/mproof.js" in out["files"]
    assert "ui/latest/devices/iphone-pro.png" in out["files"]
    assert out["purged"] is True
    put_calls = [c for c in calls if c[:4] == ["cf", "r2", "objects", "put"]]
    purge_calls = [c for c in calls if c[:3] == ["cf", "cache", "purge"]]
    assert len(put_calls) == out["uploaded"]
    assert len(purge_calls) == 1
    assert "--zone" in purge_calls[0] and "example.com" in purge_calls[0]


def test_user_config_fallback_and_fail_fast_publish(tmp_path: Path, monkeypatch, capsys) -> None:
    cfg = tmp_path / "config.json"
    cfg.write_text(
        json.dumps(
            {
                "r2_bucket": "cfg-bucket",
                "r2_public_url": "https://cfg.example.com",
                "r2_prefix": "cfg-prefix",
                "ui_url": "https://cfg.example.com/ui/latest",
            }
        ),
        encoding="utf-8",
    )
    for var in ("MPROOF_R2_BUCKET", "MPROOF_R2_PUBLIC_URL", "MPROOF_R2_PREFIX", "MPROOF_UI_URL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("MPROOF_CONFIG", str(cfg))

    run_dir = tmp_path / "run3"
    (run_dir / "images").mkdir(parents=True)
    write_html_bundle(run_dir, {"run_id": "run3", "scale": "quick", "sheet": "", "shots": []})

    def fake_run(cmd, capture_output, text):
        class R:
            returncode = 0
            stdout = ""
            stderr = ""
        return R()

    with patch("mproof.publish.subprocess.run", side_effect=fake_run):
        try:
            main(["publish", str(run_dir)])
        except SystemExit as exc:
            assert exc.code == 0

    out = json.loads(capsys.readouterr().out)
    assert out["url"] == "https://cfg.example.com/cfg-prefix/run3/index.html"

    # Fail-fast before capture_shots when --publish is missing config
    monkeypatch.setenv("MPROOF_CONFIG", str(tmp_path / "missing.json"))
    with patch("mproof.cli.capture_shots") as mock_cap:
        try:
            main(["capture", "--current", "--publish"])
        except SystemExit as exc:
            assert exc.code == 1
        mock_cap.assert_not_called()
    err = json.loads(capsys.readouterr().out)
    assert "Publishing requires" in err["error"]


def test_config_command_and_extract_feedback_json(tmp_path: Path, monkeypatch, capsys) -> None:
    cfg = tmp_path / "user_config.json"
    monkeypatch.setenv("MPROOF_CONFIG", str(cfg))
    try:
        main(["config", "--bucket", "my-proofs", "--public-url", "https://proofs.example.com", "--prefix", "mproof", "--device", "18 pro"])
    except SystemExit as exc:
        assert exc.code == 0
    cfg_out = json.loads(capsys.readouterr().out)
    assert cfg_out["config"]["r2_bucket"] == "my-proofs"
    assert cfg_out["config"]["default_device"] == "18 pro"
    assert cfg.is_file()

    # Extract with inline --feedback-json and --crop (zero-download R2 review loop)
    run_dir = tmp_path / "run_ext"
    img_dir = run_dir / "images"
    img_dir.mkdir(parents=True)
    Image.new("RGB", (400, 800), (20, 60, 100)).save(img_dir / "s1.jpg", format="JPEG")
    write_html_bundle(
        run_dir,
        {
            "run_id": "run_ext",
            "scale": "quick",
            "sheet": "images/s1.jpg",
            "shots": [
                {
                    "id": "s1",
                    "name": "home",
                    "device": "Sim",
                    "variant": "light",
                    "image": "images/s1.jpg",
                    "width": 400,
                    "height": 800,
                    "bytes": 1000,
                }
            ],
        },
    )
    external_fb = json.dumps({
        "run_id": "run_ext",
        "comments": [
            {
                "id": "c1",
                "shot_id": "s1",
                "x": 0.5,
                "y": 0.5,
                "rect": None,
                "tag": "fix",
                "note": "Pasted from browser prompt",
                "status": "open",
            }
        ],
    })
    try:
        main(["extract", str(run_dir / "index.html"), "--feedback-json", external_fb, "--crop"])
    except SystemExit as exc:
        assert exc.code == 0
    out = json.loads(capsys.readouterr().out)
    assert len(out["comments"]) == 1
    assert out["comments"][0]["note"] == "Pasted from browser prompt"
    assert Path(out["comments"][0]["crop_path"]).is_file()


def test_incremental_publish_skips_unchanged_and_force_reuploads(tmp_path: Path, capsys) -> None:
    run_dir = tmp_path / "run_inc"
    img_dir = run_dir / "images"
    img_dir.mkdir(parents=True)
    Image.new("RGB", (80, 80), (10, 20, 30)).save(img_dir / "s1.jpg", format="JPEG")
    write_html_bundle(run_dir, {"run_id": "run_inc", "scale": "quick", "sheet": "images/s1.jpg", "shots": []})

    calls: list[list[str]] = []

    def fake_run(cmd, capture_output, text):
        calls.append(cmd)
        class R:
            returncode = 0
            stdout = ""
            stderr = ""
        return R()

    with patch("mproof.publish.subprocess.run", side_effect=fake_run):
        for flag in ([], [], ["--force"]):
            try:
                main([
                    "publish", str(run_dir),
                    "--bucket", "my-proofs", "--public-url", "https://proofs.example.com", "--prefix", "mproof",
                    *flag,
                ])
            except SystemExit as exc:
                assert exc.code == 0

    lines = [json.loads(line) for line in capsys.readouterr().out.strip().splitlines()]
    assert lines[0]["uploaded"] == 2 and "skipped" not in lines[0]
    assert lines[1]["uploaded"] == 0 and lines[1]["skipped"] == 2
    assert lines[2]["uploaded"] == 2 and "skipped" not in lines[2]


def test_append_preserves_full_scale_and_bundle_id(tmp_path: Path, capsys) -> None:
    run_dir = tmp_path / "20261224-000001"
    img_dir = run_dir / "images"
    img_dir.mkdir(parents=True)
    Image.new("RGB", (80, 160), (10, 20, 30)).save(img_dir / "home-sim-light.jpg", format="JPEG")
    write_html_bundle(
        run_dir,
        {
            "run_id": "20261224-000001",
            "created_at": "2026-12-24T00:00:01+00:00",
            "bundle_id": "com.example.pipit",
            "scale": "full",
            "scale_reason": "explicit",
            "sheet": "images/home-sim-light.jpg",
            "shots": [
                {
                    "id": "home-sim-light",
                    "name": "home",
                    "device": "Sim",
                    "variant": "light",
                    "image": "images/home-sim-light.jpg",
                    "width": 80,
                    "height": 160,
                    "bytes": 1000,
                }
            ],
        },
    )

    def fake_capture(**kwargs):
        out = kwargs["images_dir"] / "snap-sim-light.jpg"
        Image.new("RGB", (80, 160), (40, 50, 60)).save(out, format="JPEG")
        return [{
            "id": "snap-sim-light",
            "name": "snap",
            "device": "Sim",
            "variant": "light",
            "args": [],
            "image": "images/snap-sim-light.jpg",
            "width": 80,
            "height": 160,
            "bytes": 1000,
        }]

    with (
        patch("mproof.cli.resolve_devices", return_value=[]),
        patch("mproof.cli.capture_shots", side_effect=fake_capture),
    ):
        try:
            main([
                "capture", "--current", "--name", "snap", "--scale", "quick",
                "--append", "20261224-000001", "--out-dir", str(tmp_path), "--inline-ui",
            ])
        except SystemExit as exc:
            assert exc.code == 0

    out = json.loads(capsys.readouterr().out)
    assert out["scale"] == "full"

    try:
        main(["extract", str(run_dir / "index.html"), "--manifest"])
    except SystemExit as exc:
        assert exc.code == 0
    manifest = json.loads(capsys.readouterr().out)
    assert manifest["scale"] == "full"
    assert manifest["bundle_id"] == "com.example.pipit"
    assert manifest["created_at"] == "2026-12-24T00:00:01+00:00"
    assert "updated_at" in manifest


def test_version_flag_and_config_permission_error(tmp_path: Path, monkeypatch, capsys) -> None:
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "mproof 0.1.0" in capsys.readouterr().out

    monkeypatch.setenv("MPROOF_CONFIG", str(tmp_path / "blocked.json"))
    with patch("pathlib.Path.read_text", side_effect=PermissionError("Operation not permitted")):
        try:
            main(["config"])
        except SystemExit as exc:
            assert exc.code == 1
    err = json.loads(capsys.readouterr().out)
    assert "permission denied" in err["error"].lower()


def test_baseline_skips_unchanged_copy_and_writes_jpeg_diff(tmp_path: Path, capsys) -> None:
    base_dir = tmp_path / "base"
    base_imgs = base_dir / "images"
    base_imgs.mkdir(parents=True)
    Image.new("RGB", (80, 160), (20, 40, 60)).save(base_imgs / "same-sim-light.jpg", format="JPEG")
    Image.new("RGB", (80, 160), (20, 40, 60)).save(base_imgs / "diff-sim-light.jpg", format="JPEG")
    write_html_bundle(
        base_dir,
        {
            "run_id": "base",
            "scale": "quick",
            "sheet": "images/same-sim-light.jpg",
            "shots": [
                {"id": "same-sim-light", "name": "same", "device": "Sim", "variant": "light", "image": "images/same-sim-light.jpg"},
                {"id": "diff-sim-light", "name": "diff", "device": "Sim", "variant": "light", "image": "images/diff-sim-light.jpg"},
            ],
        },
    )

    def fake_capture(**kwargs):
        out_dir = kwargs["images_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (80, 160), (20, 40, 60)).save(out_dir / "same-sim-light.jpg", format="JPEG")
        Image.new("RGB", (80, 160), (200, 40, 60)).save(out_dir / "diff-sim-light.jpg", format="JPEG")
        return [
            {"id": "same-sim-light", "name": "same", "device": "Sim", "variant": "light", "args": [], "image": "images/same-sim-light.jpg", "width": 80, "height": 160, "bytes": 500},
            {"id": "diff-sim-light", "name": "diff", "device": "Sim", "variant": "light", "args": [], "image": "images/diff-sim-light.jpg", "width": 80, "height": 160, "bytes": 500},
        ]

    with (
        patch("mproof.cli.resolve_devices", return_value=[]),
        patch("mproof.cli.capture_shots", side_effect=fake_capture),
    ):
        try:
            main([
                "capture", "--shot", "same", "--shot", "diff", "--bundle", "com.example.app",
                "--baseline", "base", "--out-dir", str(tmp_path), "--inline-ui",
            ])
        except SystemExit as exc:
            assert exc.code == 0

    out = json.loads(capsys.readouterr().out)
    assert out["changed_shots"] == ["diff-sim-light"]
    assert out["unchanged_shots"] == ["same-sim-light"]
    assert isinstance(out["elapsed_ms"], int)
    assert Path(out["changed_sheet"]).is_file()
    assert out["changed_sheet"].endswith("diff-sim-light.jpg")
    run_dir = Path(out["html"]).parent
    assert not (run_dir / "images" / "baseline-same-sim-light.jpg").exists()
    assert not (run_dir / "images" / "diff-same-sim-light.jpg").exists()
    baseline_copy = run_dir / "images" / "baseline-diff-sim-light.jpg"
    assert baseline_copy.is_file()
    # Hardlinked to base image (zero-copy local baseline)
    assert baseline_copy.stat().st_ino == (base_imgs / "diff-sim-light.jpg").stat().st_ino
    assert (run_dir / "images" / "diff-diff-sim-light.jpg").is_file()
