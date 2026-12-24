"""Optional Cloudflare R2 publishing via the Cloudflare `cf` CLI."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import subprocess
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from mproof.html_bundle import UI_DIR, ui_asset_paths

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


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def publish_run(
    run_dir: Path,
    bucket: str,
    public_url: str,
    prefix: str = "",
    force: bool = False,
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

    cache_path = run_dir / ".published.json"
    cache_key = f"{bucket}/{run_prefix}"
    prev_hashes: dict[str, str] = {}
    if not force and cache_path.is_file():
        try:
            cache_data = json.loads(cache_path.read_text(encoding="utf-8"))
            if isinstance(cache_data, dict) and isinstance(cache_data.get(cache_key), dict):
                prev_hashes = cache_data[cache_key]
        except (OSError, ValueError):
            prev_hashes = {}

    to_upload: list[tuple[str, str, Path, str]] = []
    new_hashes: dict[str, str] = {}
    skipped = 0
    for f in files:
        rel = f.relative_to(run_dir).as_posix()
        digest = _sha256(f)
        new_hashes[rel] = digest
        if not force and prev_hashes.get(rel) == digest:
            skipped += 1
            continue
        to_upload.append((f"{run_prefix}/{rel}", rel, f, digest))

    uploaded: list[str] = []
    if to_upload:
        with ThreadPoolExecutor(max_workers=min(10, len(to_upload))) as pool:
            futures = {
                pool.submit(_upload_file, bucket, obj_key, f): rel
                for obj_key, rel, f, _ in to_upload
            }
            for future in as_completed(futures):
                uploaded.append(future.result())

    try:
        existing_cache: dict[str, Any] = {}
        if cache_path.is_file():
            parsed = json.loads(cache_path.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                existing_cache = parsed
        existing_cache[cache_key] = new_hashes
        cache_path.write_text(json.dumps(existing_cache, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass

    url = f"{public_url.rstrip('/')}/{run_prefix}/index.html"
    res: dict[str, Any] = {"url": url, "uploaded": len(uploaded), "prefix": run_prefix}
    if skipped:
        res["skipped"] = skipped
    return res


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

    rel_paths = [asset.relative_to(UI_DIR).as_posix() for asset in assets]
    uploaded: list[str] = []
    with ThreadPoolExecutor(max_workers=min(10, max(1, len(assets)))) as pool:
        futures = {
            pool.submit(
                _upload_file,
                bucket,
                f"{clean_prefix}/{rel}" if clean_prefix else rel,
                asset,
            ): asset
            for asset, rel in zip(assets, rel_paths, strict=True)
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
        asset_urls = [f"{ui_url}/{rel}" for rel in rel_paths]
        purged = purge_urls(asset_urls, resolved_zone)

    return {
        "ui_url": ui_url,
        "uploaded": len(uploaded),
        "files": sorted(uploaded),
        "purged": purged,
    }
