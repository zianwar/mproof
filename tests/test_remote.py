import functools
import http.server
import json
import threading
from pathlib import Path

from PIL import Image

from mproof.cli import main
from mproof.html_bundle import write_html_bundle
from mproof.remote import fetch_remote_run, is_run_url, parse_run_url


def test_parse_run_url_variants() -> None:
    assert is_run_url("https://proofs.example.com/mproof/20261224-052916/index.html")
    assert not is_run_url("20261224-052916")

    run_id, html_url, base_url = parse_run_url(
        "https://proofs.example.com/mproof/20261224-052916/index.html?shot=home-sim-light#top"
    )
    assert run_id == "20261224-052916"
    assert html_url == "https://proofs.example.com/mproof/20261224-052916/index.html"
    assert base_url == "https://proofs.example.com/mproof/20261224-052916/"

    run_id2, html_url2, base_url2 = parse_run_url(
        "https://proofs.example.com/mproof/20261224-052916/"
    )
    assert run_id2 == "20261224-052916"
    assert html_url2 == "https://proofs.example.com/mproof/20261224-052916/index.html"
    assert base_url2 == "https://proofs.example.com/mproof/20261224-052916/"


def test_fetch_remote_run_and_extract_feedback_crop(tmp_path: Path, capsys) -> None:
    remote_root = tmp_path / "remote"
    run_id = "20261224-052916"
    remote_run = remote_root / "mproof" / run_id
    img_dir = remote_run / "images"
    img_dir.mkdir(parents=True)
    Image.new("RGB", (400, 800), (20, 120, 90)).save(img_dir / "s1.jpg", format="JPEG")

    manifest = {
        "run_id": run_id,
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
    }
    feedback = {
        "run_id": run_id,
        "comments": [
            {
                "id": "c1",
                "shot_id": "s1",
                "x": 0.5,
                "y": 0.5,
                "tag": "fix",
                "note": "Remote pin note",
                "status": "open",
            }
        ],
    }
    write_html_bundle(remote_run, manifest, feedback)

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(remote_root))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    local_out = tmp_path / "local_mproof"
    url = f"http://127.0.0.1:{port}/mproof/{run_id}/index.html"
    try:
        html_path, run_dir = fetch_remote_run(url, local_out)
        assert html_path == local_out / run_id / "index.html"
        assert (run_dir / "images" / "s1.jpg").is_file()
    finally:
        server.shutdown()
        server.server_close()

    # Once cached locally, extract via URL works even with the server shut down
    try:
        main(["extract", url, "--out-dir", str(local_out), "--feedback", "--crop"])
    except SystemExit as exc:
        assert exc.code == 0

    out = json.loads(capsys.readouterr().out)
    assert out["run_id"] == run_id
    assert len(out["comments"]) == 1
    assert Path(out["comments"][0]["crop_path"]).is_file()
