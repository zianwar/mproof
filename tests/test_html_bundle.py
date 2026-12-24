from pathlib import Path

from mproof.html_bundle import extract_section, write_html_bundle


def test_write_and_extract_manifest_and_feedback(tmp_path: Path) -> None:
    manifest = {
        "run_id": "20261223-120000",
        "scale": "standard",
        "sheet": "images/sheet.jpg",
        "shots": [
            {
                "id": "home-sim-light",
                "name": "home",
                "device": "iPhone Sim",
                "variant": "light",
                "image": "images/home-sim-light.jpg",
                "width": 390,
                "height": 844,
                "bytes": 12000,
            }
        ],
    }
    feedback = {
        "run_id": "20261223-120000",
        "comments": [
            {
                "id": "c1",
                "shot_id": "home-sim-light",
                "x": 0.5,
                "y": 0.25,
                "tag": "fix",
                "note": "Test </script> escaping safely",
                "status": "open",
            }
        ],
    }
    html_path = write_html_bundle(tmp_path, manifest, feedback)
    assert html_path.is_file()

    got_manifest = extract_section(html_path, "mproof-manifest")
    got_feedback = extract_section(html_path, "mproof-feedback")
    assert got_manifest["run_id"] == "20261223-120000"
    assert got_manifest["schema_version"] == 1
    assert got_manifest["shots"][0]["id"] == "home-sim-light"
    assert got_feedback["comments"][0]["note"] == "Test </script> escaping safely"


def test_thin_hosted_ui_stub(tmp_path: Path) -> None:
    manifest = {
        "run_id": "20261223-120001",
        "scale": "quick",
        "sheet": "images/s1.jpg",
        "shots": [],
    }
    html_path = write_html_bundle(
        tmp_path, manifest, ui_url="https://proofs.example.com/ui/latest/"
    )
    text = html_path.read_text(encoding="utf-8")
    assert len(text) < 1500
    assert 'href="https://proofs.example.com/ui/latest/mproof.css"' in text
    assert 'src="https://proofs.example.com/ui/latest/mproof.js"' in text
    assert "__MPROOF_DEVICE_ICONS__" not in text
    assert extract_section(html_path, "mproof-manifest")["run_id"] == "20261223-120001"

    inline_dir = tmp_path / "inline"
    inline_html = write_html_bundle(inline_dir, manifest, ui_url=None)
    inline_text = inline_html.read_text(encoding="utf-8")
    assert "__MPROOF_DEVICE_ICONS__" in inline_text
    assert "iphone-pro.png" in inline_text
