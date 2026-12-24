"""Optional Cloudflare R2 publishing via the Cloudflare `cf` CLI."""

from __future__ import annotations

import json
import mimetypes
import subprocess
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from mproof.html_bundle import ui_asset_paths

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".json": "application/json; charset=utf-8",
}


def _content_type(path: Path) -> str:
    return CONTENT_TYPES.get(
        path.suffix.lower(),
        mimetypes.guess_type(str(path))[0] or "application/octet-stream",
    )


def _upload_file(bucket: str, key: str, file_path: Path) -> str:
    cmd = [
        "cf",
        "r2",
        "objects",
        "put",
        key,
        "--bucket-name",
        bucket,
        "--file",
        str(file_path),
        "--content-type",
        _content_type(file_path),
        "--quiet",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip()
        raise RuntimeError(f"cf upload failed for {key}: {err}")
    return key


def publish_run(
    run_dir: Path,
    bucket: str,
    public_url: str,
    prefix: str = "",
) -> dict[str, Any]:
    if not run_dir.is_dir():
        raise FileNotFoundError(f"Run directory not found: {run_dir}")
    index_html = run_dir / "index.html"
    if not index_html.is_file():
        raise FileNotFoundError(f"index.html not found in {run_dir}")

    files: list[Path] = [index_html]
    images_dir = run_dir / "images"
    if images_dir.is_dir():
        for p in sorted(images_dir.rglob("*")):
            if not p.is_file() or p.name.startswith("."):
                continue
            if "crops" in p.relative_to(images_dir).parts:
                continue
            files.append(p)

    clean_prefix = prefix.strip("/")
    run_prefix = f"{clean_prefix}/{run_dir.name}" if clean_prefix else run_dir.name

    uploaded: list[str] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {
            pool.submit(_upload_file, bucket, f"{run_prefix}/{f.relative_to(run_dir).as_posix()}", f): f
            for f in files
        }
        for future in as_completed(futures):
            uploaded.append(future.result())

    url = f"{public_url.rstrip('/')}/{run_prefix}/index.html"
    return {"url": url, "uploaded": len(uploaded), "prefix": run_prefix}


def _infer_zone(public_url: str) -> str | None:
    host = (urllib.parse.urlparse(public_url).hostname or "").strip(".")
    parts = [p for p in host.split(".") if p]
    if len(parts) < 2:
        return None
    return ".".join(parts[-2:])


def purge_urls(urls: list[str], zone: str) -> bool:
    cmd = [
        "cf",
        "cache",
        "purge",
        "--zone",
        zone,
        "--force",
        "--quiet",
        "--body",
        json.dumps({"files": urls}),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode == 0


def publish_ui(
    bucket: str,
    public_url: str,
    prefix: str = "ui/latest",
    zone: str | None = None,
) -> dict[str, Any]:
    assets = ui_asset_paths()
    clean_prefix = prefix.strip("/")

    uploaded: list[str] = []
    with ThreadPoolExecutor(max_workers=len(assets)) as pool:
        futures = {
            pool.submit(
                _upload_file,
                bucket,
                f"{clean_prefix}/{asset.name}" if clean_prefix else asset.name,
                asset,
            ): asset
            for asset in assets
        }
        for future in as_completed(futures):
            uploaded.append(future.result())

    ui_url = (
        f"{public_url.rstrip('/')}/{clean_prefix}"
        if clean_prefix
        else public_url.rstrip("/")
    )
    resolved_zone = zone or _infer_zone(public_url)
    purged = False
    if resolved_zone:
        asset_urls = [f"{ui_url}/{asset.name}" for asset in assets]
        purged = purge_urls(asset_urls, resolved_zone)

    return {
        "ui_url": ui_url,
        "uploaded": len(uploaded),
        "files": sorted(uploaded),
        "purged": purged,
    }
