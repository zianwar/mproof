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

from mproof.imaging import convert_shot, frames_differ_pct, is_likely_blank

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
        return [_ensure_booted(d) for d in selected]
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
) -> list[dict[str, Any]]:
    for v in variants:
        if v not in VARIANT_SETTINGS:
            raise ValueError(f"Unknown variant '{v}'. Valid: {', '.join(VARIANT_SETTINGS)}")

    if app_path is not None:
        _run(["xcrun", "simctl", "install", device.udid, str(app_path)])

    if not keep_status_bar:
        _run(
            [
                "xcrun",
                "simctl",
                "status_bar",
                device.udid,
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

    captured: list[dict[str, Any]] = []
    mutated_appearance = False
    mutated_content_size = False
    cur_appearance: str | None = None
    cur_content_size: str | None = None
    try:
        for shot_name, shot_args in shots:
            if not current_only:
                if not bundle_id:
                    raise RuntimeError("Bundle ID is required unless --current is set.")
                _run(["xcrun", "simctl", "terminate", device.udid, bundle_id], check=False)
                if cur_appearance != "light":
                    _run(["xcrun", "simctl", "ui", device.udid, "appearance", "light"], check=False)
                    cur_appearance = "light"
                    mutated_appearance = True
                if cur_content_size != "large":
                    _run(["xcrun", "simctl", "ui", device.udid, "content_size", "large"], check=False)
                    cur_content_size = "large"
                    mutated_content_size = True
                _run(["xcrun", "simctl", "launch", device.udid, bundle_id, *shot_args])
                if wait_launch > 0:
                    time.sleep(wait_launch)

            for v_idx, variant in enumerate(variants):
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
                if not current_only and v_idx == 0:
                    prev_tmp = images_dir / f".{shot_id}.prev.png"
                    try:
                        for _ in range(4):
                            if not is_likely_blank(tmp_png):
                                time.sleep(0.35)
                                _run(["xcrun", "simctl", "io", device.udid, "screenshot", "--type=png", str(prev_tmp)])
                                settled = (
                                    not is_likely_blank(prev_tmp)
                                    and frames_differ_pct(tmp_png, prev_tmp) < 1.5
                                )
                                prev_tmp.replace(tmp_png)
                                if settled:
                                    break
                            else:
                                time.sleep(0.6)
                                _run(["xcrun", "simctl", "io", device.udid, "screenshot", "--type=png", str(tmp_png)])
                    finally:
                        if prev_tmp.exists():
                            prev_tmp.unlink()
                blank = is_likely_blank(tmp_png)
                width, height, size_bytes = convert_shot(tmp_png, out_path, lossless=lossless)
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
                    "bytes": size_bytes,
                }
                if blank:
                    shot_entry["blank"] = True
                captured.append(shot_entry)
    finally:
        if mutated_appearance:
            _run(["xcrun", "simctl", "ui", device.udid, "appearance", "light"], check=False)
        if mutated_content_size:
            _run(["xcrun", "simctl", "ui", device.udid, "content_size", "large"], check=False)
        if not keep_status_bar:
            _run(["xcrun", "simctl", "status_bar", device.udid, "clear"], check=False)

    return captured


def capture_shots(
    devices: list[SimDevice],
    bundle_id: str | None,
    shots: list[tuple[str, list[str]]],
    variants: list[str],
    current_only: bool,
    images_dir: Path,
    app_path: Path | None = None,
    wait_launch: float = 1.0,
    wait_ui: float = 0.9,
    keep_status_bar: bool = False,
    lossless: bool = False,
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
