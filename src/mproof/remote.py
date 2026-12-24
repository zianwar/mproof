"""Remote run-URL parsing and lazy local caching for mproof bundles."""

from __future__ import annotations

import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from mproof.html_bundle import extract_section


def is_run_url(target: str) -> bool:
    return target.startswith("http://") or target.startswith("https://")


def parse_run_url(url: str) -> tuple[str, str, str]:
    """Return (run_id, html_url, base_url) for a published mproof run URL."""
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Invalid run URL: {url}")

    segments = [s for s in parsed.path.split("/") if s]
    if not segments:
        raise ValueError(f"Cannot extract run-id from URL path: {url}")

    if segments[-1].lower().endswith(".html"):
        html_name = segments[-1]
        dir_segments = segments[:-1]
    else:
        html_name = "index.html"
        dir_segments = segments

    if not dir_segments:
        raise ValueError(f"Cannot extract run-id from URL path: {url}")

    run_id = urllib.parse.unquote(dir_segments[-1])
    if not run_id or run_id in {".", ".."} or "/" in run_id or "\\" in run_id:
        raise ValueError(f"Invalid run-id '{run_id}' extracted from URL: {url}")

    base_path = "/" + "/".join(dir_segments) + "/"
    base_url = urllib.parse.urlunparse((parsed.scheme, parsed.netloc, base_path, "", "", ""))
    html_url = urllib.parse.urljoin(base_url, html_name)
    return run_id, html_url, base_url


def _download_file(url: str, dest: Path, timeout: float = 20.0) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "mproof"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    tmp = dest.with_name(f".{dest.name}.part")
    tmp.write_bytes(data)
    tmp.replace(dest)


def _filter_safe_rel_paths(paths: list[str]) -> list[str]:
    safe: list[str] = []
    seen: set[str] = set()
    for rel in paths:
        if not rel or rel in seen or rel.startswith("/") or ".." in Path(rel).parts:
            continue
        seen.add(rel)
        safe.append(rel)
    return safe


def _all_manifest_assets(manifest: dict[str, Any]) -> list[str]:
    candidates: list[str] = []
    sheet = manifest.get("sheet")
    if isinstance(sheet, str) and sheet:
        candidates.append(sheet)
    for shot in manifest.get("shots", []):
        for key in ("image", "baseline_image", "diff_image"):
            val = shot.get(key)
            if isinstance(val, str) and val:
                candidates.append(val)
    return _filter_safe_rel_paths(candidates)


def fetch_remote_html(url: str, out_dir: Path, timeout: float = 20.0) -> tuple[Path, Path, str]:
    """Download only index.html (~1 KB) for a remote run URL if not already cached locally."""
    run_id, html_url, base_url = parse_run_url(url)
    run_dir = out_dir / run_id
    local_html = run_dir / "index.html"
    if not local_html.is_file():
        _download_file(html_url, local_html, timeout=timeout)
    return local_html, run_dir, base_url


def ensure_remote_assets(
    base_url: str,
    run_dir: Path,
    rel_paths: list[str],
    timeout: float = 20.0,
) -> None:
    """Download only the specified missing relative asset files in parallel."""
    missing: list[tuple[str, Path]] = []
    for rel in _filter_safe_rel_paths(rel_paths):
        dest = run_dir / rel
        if not dest.is_file():
            missing.append((urllib.parse.urljoin(base_url, rel), dest))

    if not missing:
        return

    with ThreadPoolExecutor(max_workers=min(6, len(missing))) as pool:
        futures = [
            pool.submit(_download_file, asset_url, dest, timeout)
            for asset_url, dest in missing
        ]
        for future in as_completed(futures):
            future.result()


def fetch_remote_run(url: str, out_dir: Path, timeout: float = 20.0) -> tuple[Path, Path]:
    """Download index.html plus all manifest assets for a remote run URL."""
    local_html, run_dir, base_url = fetch_remote_html(url, out_dir, timeout=timeout)
    manifest = extract_section(local_html, "mproof-manifest")
    ensure_remote_assets(base_url, run_dir, _all_manifest_assets(manifest), timeout=timeout)
    return local_html, run_dir
