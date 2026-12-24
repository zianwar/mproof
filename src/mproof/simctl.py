"""Dynamic iOS Simulator discovery, state management, and capture."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mproof.imaging import convert_shot, inspect_frame, thumbs_differ_pct

VARIANT_SETTINGS: dict[str, tuple[str, str]] = {
    "light": ("light", "large"),
    "dark": ("dark", "large"),
    "ax-l": ("light", "accessibility-large"),
    "ax-xl": ("light", "accessibility-extra-large"),
    "ax-xxl": ("light", "accessibility-extra-extra-large"),
    "dark-ax-xl": ("dark", "accessibility-extra-large"),
}


@dataclass(frozen=True)
class SimDevice:
    udid: str
    name: str
    runtime: str
    state: str

    @property
    def slug(self) -> str:
        return slugify(self.name)


def slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return cleaned or "shot"


def _parse_runtime_version(runtime: str) -> tuple[int, ...]:
    nums = [int(n) for n in re.findall(r"\d+", runtime)]
    return tuple(nums) if nums else (0,)


def _run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        err = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"Command failed ({' '.join(cmd)}): {err}")
    return result


def _iphone_model_rank(name: str) -> tuple[int, int, int]:
    """Return (is_standard_pro, generation, tier) for preferring latest iPhone Pro."""
    low = name.lower()
    gen_match = re.search(r"iphone\s+(\d+)", low)
    gen = int(gen_match.group(1)) if gen_match else 0

    if "pro" in low and "max" not in low:
        return (1, gen, 5)
    if "pro max" in low:
        return (0, gen, 4)
    if gen > 0 and not any(tok in low for tok in ("plus", "air", "mini", "se", "duo")) and not re.search(r"\d+e\b", low):
        return (0, gen, 3)
    if "air" in low or "plus" in low:
        return (0, gen, 2)
    if re.search(r"\d+e\b", low) or any(tok in low for tok in ("mini", "se", "duo")):
        return (0, gen, 1)
    return (0, gen, 0)


def _auto_sort_key(d: SimDevice) -> tuple[Any, ...]:
    is_pro, gen, tier = _iphone_model_rank(d.name)
    return (_parse_runtime_version(d.runtime), is_pro, gen, tier, d.state == "Booted", d.name)


def parse_available_iphones(payload: dict[str, Any]) -> list[SimDevice]:
    devices: list[SimDevice] = []
    for runtime, entries in payload.get("devices", {}).items():
        if "iOS" not in runtime:
            continue
        for entry in entries:
            if not entry.get("isAvailable", True):
                continue
            name = entry.get("name", "")
            if "iPhone" not in name:
                continue
            devices.append(
                SimDevice(
                    udid=entry["udid"],
                    name=name,
                    runtime=runtime,
                    state=entry.get("state", "Shutdown"),
                )
            )
    devices.sort(key=_auto_sort_key, reverse=True)
    return devices


def list_available_iphones() -> list[SimDevice]:
    proc = _run(["xcrun", "simctl", "list", "devices", "available", "-j"])
    return parse_available_iphones(json.loads(proc.stdout))


def _ensure_booted(device: SimDevice) -> SimDevice:
    if device.state == "Booted":
        return device
    _run(["xcrun", "simctl", "boot", device.udid], check=False)
    _run(["xcrun", "simctl", "bootstatus", device.udid, "-b"])
    return SimDevice(udid=device.udid, name=device.name, runtime=device.runtime, state="Booted")


def resolve_devices(
    spec: str,
    available: list[SimDevice] | None = None,
    boot: bool = True,
) -> list[SimDevice]:
    devices = available if available is not None else list_available_iphones()
    if not devices:
        raise RuntimeError("No available iOS iPhone simulators found.")

    tokens = [t.strip() for t in spec.split(",") if t.strip()]
    if not tokens:
        tokens = ["auto"]

    selected: list[SimDevice] = []
    seen: set[str] = set()

    for token in tokens:
        low = token.lower()
        if low == "auto":
            ranked = sorted(devices, key=_auto_sort_key, reverse=True)
            pick = ranked[0]
            if pick.udid not in seen:
                seen.add(pick.udid)
                selected.append(pick)
        elif low == "booted":
            booted = sorted(
                [d for d in devices if d.state == "Booted"],
                key=_auto_sort_key,
                reverse=True,
            )
            pick = booted[0] if booted else sorted(devices, key=_auto_sort_key, reverse=True)[0]
            if pick.udid not in seen:
                seen.add(pick.udid)
                selected.append(pick)
        elif low == "all-booted":
            booted = sorted(
                [d for d in devices if d.state == "Booted"],
                key=_auto_sort_key,
                reverse=True,
            )
            picks = booted if booted else [sorted(devices, key=_auto_sort_key, reverse=True)[0]]
            for pick in picks:
                if pick.udid not in seen:
                    seen.add(pick.udid)
                    selected.append(pick)
        else:
            ranked = sorted(devices, key=_auto_sort_key, reverse=True)
            match = next((d for d in ranked if d.udid.lower() == low), None)
            if match is None:
                match = next((d for d in ranked if d.name.lower() == low), None)
            if match is None:
                match = next((d for d in ranked if d.name.lower().endswith(low)), None)
            if match is None:
                match = next((d for d in ranked if low in d.name.lower()), None)
            if match is None:
                raise RuntimeError(f"No available iPhone simulator matching '{token}'.")
            if match.udid not in seen:
                seen.add(match.udid)
                selected.append(match)

    if boot:
        if len(selected) == 1:
            return [_ensure_booted(selected[0])]
        booted_by_udid: dict[str, SimDevice] = {}
        with ThreadPoolExecutor(max_workers=len(selected)) as pool:
            futures = {pool.submit(_ensure_booted, d): d.udid for d in selected}
            for future in as_completed(futures):
                dev = future.result()
                booted_by_udid[dev.udid] = dev
        return [booted_by_udid[d.udid] for d in selected]
    return selected


def detect_bundle_id(cwd: Path) -> str | None:
    pbxprojs = sorted(cwd.glob("*.xcodeproj/project.pbxproj"))
    if not pbxprojs:
        return None
    pattern = re.compile(r"PRODUCT_BUNDLE_IDENTIFIER\s*=\s*\"?([^;\"]+)\"?;")
    candidates: set[str] = set()
    for pbx in pbxprojs:
        try:
            text = pbx.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for match in pattern.finditer(text):
            bid = match.group(1).strip()
            if not bid or "$(" in bid:
                continue
            low = bid.lower()
            if any(tok in low for tok in ("tests", "uitests", "widget", "extension")):
                continue
            candidates.add(bid)
    if len(candidates) == 1:
        return next(iter(candidates))
    return None


def parse_shot_spec(raw: str) -> tuple[str, list[str]]:
    if ":" in raw:
        name, args_str = raw.split(":", 1)
        return slugify(name), shlex.split(args_str)
    return slugify(raw), []


def parse_url_spec(raw: str) -> tuple[str, str]:
    if ":" not in raw:
        raise ValueError(f"Invalid --url spec '{raw}'. Expected 'label:scheme://path'.")
    name, url = raw.split(":", 1)
    url = url.strip()
    if "://" not in url:
        raise ValueError(f"Invalid URL '{url}' in --url spec '{raw}'. Expected scheme://path.")
    return slugify(name), url


def _app_binary_mtime(app_bundle: Path) -> float | None:
    if not app_bundle.is_dir():
        return None
    binary = app_bundle / app_bundle.stem
    if binary.is_file():
        try:
            return binary.stat().st_mtime
        except OSError:
            return None
    try:
        return app_bundle.stat().st_mtime
    except OSError:
        return None


def check_stale_app(
    udid: str,
    bundle_id: str,
    *,
    search_roots: list[Path] | None = None,
    min_delta_s: float = 5.0,
) -> str | None:
    """Warn if a newer simulator .app exists in DerivedData than what is installed."""
    proc = _run(["xcrun", "simctl", "get_app_container", udid, bundle_id, "app"], check=False)
    if proc.returncode != 0:
        return None
    installed_path = Path(proc.stdout.strip())
    installed_mtime = _app_binary_mtime(installed_path)
    if installed_mtime is None:
        return None
    app_name = installed_path.name

    patterns: list[tuple[Path, str]] = []
    if search_roots is not None:
        for root in search_roots:
            patterns.append((root, f"Build/Products/*-iphonesimulator/{app_name}"))
    else:
        patterns.append((Path("/tmp"), f"DerivedData-*/Build/Products/*-iphonesimulator/{app_name}"))
        patterns.append(
            (Path.home() / "Library" / "Developer" / "Xcode" / "DerivedData", f"*/Build/Products/*-iphonesimulator/{app_name}")
        )

    newest_path: Path | None = None
    newest_mtime = installed_mtime
    for root, glob_pat in patterns:
        if not root.is_dir():
            continue
        try:
            for candidate in root.glob(glob_pat):
                mtime = _app_binary_mtime(candidate)
                if mtime is not None and mtime > newest_mtime + min_delta_s:
                    newest_mtime = mtime
                    newest_path = candidate
        except OSError:
            continue

    if newest_path is None:
        return None
    age_s = int(newest_mtime - installed_mtime)
    return (
        f"Installed {app_name} is {age_s}s older than {newest_path}. "
        f"Re-run with --app '{newest_path}' to capture the latest build."
    )


def _apply_status_bar_override(udid: str) -> None:
    _run(
        [
            "xcrun",
            "simctl",
            "status_bar",
            udid,
            "override",
            "--time",
            "09:41",
            "--batteryState",
            "charged",
            "--batteryLevel",
            "100",
            "--wifiBars",
            "3",
            "--cellularBars",
            "4",
        ],
        check=False,
    )


def _read_ui_state(udid: str) -> tuple[str | None, str | None]:
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_app = pool.submit(_run, ["xcrun", "simctl", "ui", udid, "appearance"], False)
        f_cs = pool.submit(_run, ["xcrun", "simctl", "ui", udid, "content_size"], False)
        app_proc = f_app.result()
        cs_proc = f_cs.result()
    cur_app = app_proc.stdout.strip().lower() if app_proc.returncode == 0 else None
    cur_cs = cs_proc.stdout.strip().lower() if cs_proc.returncode == 0 else None
    return (cur_app or None), (cur_cs or None)


def _capture_for_device(
    device: SimDevice,
    bundle_id: str | None,
    shots: list[tuple[str, list[str]]],
    variants: list[str],
    current_only: bool,
    images_dir: Path,
    app_path: Path | None,
    wait_launch: float,
    wait_ui: float,
    keep_status_bar: bool,
    lossless: bool,
    url_shots: list[tuple[str, str]] | None = None,
) -> list[dict[str, Any]]:
    for v in variants:
        if v not in VARIANT_SETTINGS:
            raise ValueError(f"Unknown variant '{v}'. Valid: {', '.join(VARIANT_SETTINGS)}")

    if app_path is not None:
        _run(["xcrun", "simctl", "install", device.udid, str(app_path)])

    orig_appearance, orig_content_size = _read_ui_state(device.udid)
    cur_appearance = orig_appearance
    cur_content_size = orig_content_size
    mutated_appearance = False
    mutated_content_size = False
    applied_status_bar = False

    if current_only and not keep_status_bar:
        _apply_status_bar_override(device.udid)
        applied_status_bar = True

    all_items: list[tuple[str, str, list[str], str | None]] = [
        ("launch", name, args, None) for name, args in shots
    ]
    for name, url in url_shots or []:
        all_items.append(("url", name, [], url))

    captured: list[dict[str, Any]] = []
    pending_conversions: list[tuple[int, Any]] = []
    app_launched = bool(shots)

    with ThreadPoolExecutor(max_workers=2) as conv_pool:
        try:
            for shot_idx, (kind, shot_name, shot_args, shot_url) in enumerate(all_items):
                # Snake-order variants on multi-variant runs so the next shot launches
                # directly into the current appearance/content_size without extra resets.
                shot_variants = (
                    list(reversed(variants))
                    if len(variants) > 1 and shot_idx % 2 == 1
                    else list(variants)
                )

                if not current_only:
                    first_app, first_cs = VARIANT_SETTINGS[shot_variants[0]]
                    if kind == "url" and shot_url is not None:
                        if cur_appearance != first_app:
                            _run(["xcrun", "simctl", "ui", device.udid, "appearance", first_app], check=False)
                            cur_appearance = first_app
                            mutated_appearance = True
                        if cur_content_size != first_cs:
                            _run(["xcrun", "simctl", "ui", device.udid, "content_size", first_cs], check=False)
                            cur_content_size = first_cs
                            mutated_content_size = True
                        if not app_launched and bundle_id:
                            launched_at = time.monotonic()
                            _run(["xcrun", "simctl", "launch", device.udid, bundle_id], check=False)
                            sb_future = None
                            if not keep_status_bar and not applied_status_bar:
                                sb_future = conv_pool.submit(_apply_status_bar_override, device.udid)
                                applied_status_bar = True
                            remaining = wait_launch - (time.monotonic() - launched_at)
                            if remaining > 0:
                                time.sleep(remaining)
                            if sb_future is not None:
                                sb_future.result()
                            app_launched = True
                        _run(["xcrun", "simctl", "openurl", device.udid, shot_url])
                        if not keep_status_bar and not applied_status_bar:
                            _apply_status_bar_override(device.udid)
                            applied_status_bar = True
                        nav_wait = min(wait_ui, 0.35) if wait_ui > 0 else 0.0
                        if nav_wait > 0:
                            time.sleep(nav_wait)
                    else:
                        if not bundle_id:
                            raise RuntimeError("Bundle ID is required unless --current is set.")
                        _run(["xcrun", "simctl", "terminate", device.udid, bundle_id], check=False)
                        if cur_appearance != first_app:
                            _run(["xcrun", "simctl", "ui", device.udid, "appearance", first_app], check=False)
                            cur_appearance = first_app
                            mutated_appearance = True
                        if cur_content_size != first_cs:
                            _run(["xcrun", "simctl", "ui", device.udid, "content_size", first_cs], check=False)
                            cur_content_size = first_cs
                            mutated_content_size = True
                        launched_at = time.monotonic()
                        _run(["xcrun", "simctl", "launch", device.udid, bundle_id, *shot_args])
                        # Re-apply status bar override during the launch wait so it costs ~0ms
                        # and stays locked even if iOS Simulator resets overrides mid-run.
                        sb_future = None
                        if not keep_status_bar:
                            sb_future = conv_pool.submit(_apply_status_bar_override, device.udid)
                            applied_status_bar = True
                        remaining = wait_launch - (time.monotonic() - launched_at)
                        if remaining > 0:
                            time.sleep(remaining)
                        if sb_future is not None:
                            sb_future.result()
                        app_launched = True

                for v_idx, variant in enumerate(shot_variants):
                    appearance, content_size = VARIANT_SETTINGS[variant]
                    changed = False
                    if appearance != cur_appearance:
                        _run(["xcrun", "simctl", "ui", device.udid, "appearance", appearance])
                        cur_appearance = appearance
                        mutated_appearance = True
                        changed = True
                    if content_size != cur_content_size:
                        _run(["xcrun", "simctl", "ui", device.udid, "content_size", content_size])
                        cur_content_size = content_size
                        mutated_content_size = True
                        changed = True
                    if changed and wait_ui > 0:
                        time.sleep(wait_ui)

                    shot_id = f"{shot_name}-{device.slug}-{variant}"
                    tmp_png = images_dir / f".{shot_id}.tmp.png"
                    ext = "png" if lossless else "jpg"
                    out_path = images_dir / f"{shot_id}.{ext}"

                    _run(["xcrun", "simctl", "io", device.udid, "screenshot", "--type=png", str(tmp_png)])
                    blank, cur_thumb, width, height = inspect_frame(tmp_png)

                    if not current_only and v_idx == 0:
                        prev_tmp = images_dir / f".{shot_id}.prev.png"
                        try:
                            for _ in range(4):
                                if not blank:
                                    time.sleep(0.28)
                                    _run(
                                        [
                                            "xcrun",
                                            "simctl",
                                            "io",
                                            device.udid,
                                            "screenshot",
                                            "--type=png",
                                            str(prev_tmp),
                                        ]
                                    )
                                    next_blank, next_thumb, next_w, next_h = inspect_frame(prev_tmp)
                                    settled = (
                                        not next_blank
                                        and thumbs_differ_pct(cur_thumb, next_thumb) < 1.5
                                    )
                                    prev_tmp.replace(tmp_png)
                                    blank, cur_thumb, width, height = next_blank, next_thumb, next_w, next_h
                                    if settled:
                                        break
                                else:
                                    time.sleep(0.45)
                                    _run(
                                        [
                                            "xcrun",
                                            "simctl",
                                            "io",
                                            device.udid,
                                            "screenshot",
                                            "--type=png",
                                            str(tmp_png),
                                        ]
                                    )
                                    blank, cur_thumb, width, height = inspect_frame(tmp_png)
                        finally:
                            if prev_tmp.exists():
                                prev_tmp.unlink()

                    shot_entry: dict[str, Any] = {
                        "id": shot_id,
                        "name": shot_name,
                        "device": device.name,
                        "device_udid": device.udid,
                        "variant": variant,
                        "args": shot_args,
                        "image": f"images/{out_path.name}",
                        "width": width,
                        "height": height,
                        "bytes": 0,
                    }
                    if shot_url is not None:
                        shot_entry["url"] = shot_url
                    if blank:
                        shot_entry["blank"] = True
                    idx = len(captured)
                    captured.append(shot_entry)
                    # Overlap Pillow JPEG encoding with the next shot's simctl calls.
                    pending_conversions.append(
                        (idx, conv_pool.submit(convert_shot, tmp_png, out_path, lossless))
                    )
        finally:
            for idx, fut in pending_conversions:
                w, h, size_bytes = fut.result()
                captured[idx]["width"] = w
                captured[idx]["height"] = h
                captured[idx]["bytes"] = size_bytes
            restore_tasks: list[list[str]] = []
            if mutated_appearance and orig_appearance and cur_appearance != orig_appearance:
                restore_tasks.append(["xcrun", "simctl", "ui", device.udid, "appearance", orig_appearance])
            if mutated_content_size and orig_content_size and cur_content_size != orig_content_size:
                restore_tasks.append(["xcrun", "simctl", "ui", device.udid, "content_size", orig_content_size])
            if applied_status_bar and not keep_status_bar:
                restore_tasks.append(["xcrun", "simctl", "status_bar", device.udid, "clear"])
            if restore_tasks:
                with ThreadPoolExecutor(max_workers=len(restore_tasks)) as restore_pool:
                    list(restore_pool.map(lambda cmd: _run(cmd, check=False), restore_tasks))

    return captured


def capture_shots(
    devices: list[SimDevice],
    bundle_id: str | None,
    shots: list[tuple[str, list[str]]],
    variants: list[str],
    current_only: bool,
    images_dir: Path,
    app_path: Path | None = None,
    wait_launch: float = 1.25,
    wait_ui: float = 0.9,
    keep_status_bar: bool = False,
    lossless: bool = False,
    url_shots: list[tuple[str, str]] | None = None,
) -> list[dict[str, Any]]:
    images_dir.mkdir(parents=True, exist_ok=True)

    def _run_one(device: SimDevice) -> list[dict[str, Any]]:
        return _capture_for_device(
            device,
            bundle_id,
            shots,
            variants,
            current_only,
            images_dir,
            app_path,
            wait_launch,
            wait_ui,
            keep_status_bar,
            lossless,
            url_shots=url_shots,
        )

    if len(devices) == 1:
        return _run_one(devices[0])

    results_by_udid: dict[str, list[dict[str, Any]]] = {}
    with ThreadPoolExecutor(max_workers=len(devices)) as pool:
        futures = {pool.submit(_run_one, device): device.udid for device in devices}
        for future in as_completed(futures):
            results_by_udid[futures[future]] = future.result()

    ordered: list[dict[str, Any]] = []
    for device in devices:
        ordered.extend(results_by_udid.get(device.udid, []))
    return ordered
