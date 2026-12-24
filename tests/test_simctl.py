from pathlib import Path
from unittest.mock import patch

from PIL import Image

from mproof.simctl import (
    SimDevice,
    _capture_for_device,
    check_stale_app,
    detect_bundle_id,
    parse_available_iphones,
    parse_shot_spec,
    parse_url_spec,
    resolve_devices,
)


def test_parse_and_resolve_devices_prefers_latest_pro_and_supports_booted() -> None:
    payload = {
        "devices": {
            "com.apple.CoreSimulator.SimRuntime.iOS-18-0": [
                {"udid": "U-OLD", "name": "iPhone 16 Pro", "state": "Shutdown", "isAvailable": True},
                {"udid": "U-IPAD", "name": "iPad Test", "state": "Booted", "isAvailable": True},
            ],
            "com.apple.CoreSimulator.SimRuntime.iOS-27-3": [
                {"udid": "U-18-PRO", "name": "iPhone 18 Pro", "state": "Shutdown", "isAvailable": True},
                {"udid": "U-18-MAX", "name": "iPhone 18 Pro Max", "state": "Booted", "isAvailable": True},
                {"udid": "U-17-PRO", "name": "iPhone 17 Pro", "state": "Booted", "isAvailable": True},
                {"udid": "U-17E", "name": "iPhone 17e", "state": "Booted", "isAvailable": True},
                {"udid": "U-UNAVAIL", "name": "iPhone Dead", "state": "Shutdown", "isAvailable": False},
            ],
        }
    }
    devices = parse_available_iphones(payload)
    # Latest runtime + standard Pro (non-Max) ranks #1
    assert devices[0].udid == "U-18-PRO"
    assert devices[-1].udid == "U-OLD"

    # auto prefers latest iPhone Pro (iPhone 18 Pro) even if Pro Max / 17e are booted
    auto = resolve_devices("auto", available=devices, boot=False)
    assert [d.udid for d in auto] == ["U-18-PRO"]

    # booted stays strictly within booted devices, preferring Pro over Pro Max / e
    booted = resolve_devices("booted", available=devices, boot=False)
    assert [d.udid for d in booted] == ["U-17-PRO"]

    all_booted = resolve_devices("all-booted", available=devices, boot=False)
    assert [d.udid for d in all_booted] == ["U-17-PRO", "U-18-MAX", "U-17E"]

    # "18 pro" matches iPhone 18 Pro (exact suffix), not iPhone 18 Pro Max
    by_sub = resolve_devices("18 pro", available=devices, boot=False)
    assert [d.udid for d in by_sub] == ["U-18-PRO"]

    by_udid = resolve_devices("u-old", available=devices, boot=False)
    assert [d.udid for d in by_udid] == ["U-OLD"]


def test_parse_shot_spec() -> None:
    name, args = parse_shot_spec("Home View:--demo-seed --tab-home")
    assert name == "home-view"
    assert args == ["--demo-seed", "--tab-home"]

    name2, args2 = parse_shot_spec("settings")
    assert name2 == "settings"
    assert args2 == []


def test_detect_bundle_id_filters_tests_and_widgets(tmp_path: Path) -> None:
    proj = tmp_path / "Sample.xcodeproj"
    proj.mkdir()
    (proj / "project.pbxproj").write_text(
        """
        PRODUCT_BUNDLE_IDENTIFIER = com.example.app;
        PRODUCT_BUNDLE_IDENTIFIER = com.example.app.Tests;
        PRODUCT_BUNDLE_IDENTIFIER = com.example.app.Widget;
        PRODUCT_BUNDLE_IDENTIFIER = $(PRODUCT_BUNDLE_IDENTIFIER);
        """,
        encoding="utf-8",
    )
    assert detect_bundle_id(tmp_path) == "com.example.app"


def test_capture_for_device_skips_redundant_ui_writes_and_snake_orders(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], check: bool = True):
        calls.append(cmd)
        if cmd[:3] == ["xcrun", "simctl", "ui"] and len(cmd) == 5:
            val = "light" if cmd[4] == "appearance" else "large"
            return type("R", (), {"returncode": 0, "stdout": val + "\n", "stderr": ""})()
        if cmd[:3] == ["xcrun", "simctl", "io"] and "screenshot" in cmd:
            out_path = Path(cmd[-1])
            out_path.parent.mkdir(parents=True, exist_ok=True)
            im = Image.new("RGB", (60, 120), (20, 40, 80))
            for y in range(20, 80):
                for x in range(10, 50):
                    im.putpixel((x, y), (200, 100, 50))
            im.save(out_path, format="PNG")
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    dev = SimDevice(udid="U-1", name="iPhone 18 Pro", runtime="iOS-27-3", state="Booted")
    with patch("mproof.simctl._run", side_effect=fake_run):
        # Single quick variant matching current light/large -> zero ui write calls
        _capture_for_device(
            device=dev,
            bundle_id="com.example.app",
            shots=[("home", ["--demo-seed"])],
            variants=["light"],
            current_only=False,
            images_dir=tmp_path / "quick",
            app_path=None,
            wait_launch=0.0,
            wait_ui=0.0,
            keep_status_bar=True,
            lossless=False,
        )
    ui_writes = [c for c in calls if c[:3] == ["xcrun", "simctl", "ui"] and len(c) == 6]
    assert ui_writes == []

    calls.clear()
    with patch("mproof.simctl._run", side_effect=fake_run):
        shots = _capture_for_device(
            device=dev,
            bundle_id="com.example.app",
            shots=[("home", ["--demo-seed"]), ("subs", ["--demo-seed"])],
            variants=["light", "dark", "ax-xl"],
            current_only=False,
            images_dir=tmp_path / "std",
            app_path=None,
            wait_launch=0.0,
            wait_ui=0.0,
            keep_status_bar=True,
            lossless=False,
        )
    # Shot 1: light -> dark -> ax-xl; Shot 2 snake-orders: ax-xl -> dark -> light
    assert [(s["name"], s["variant"]) for s in shots] == [
        ("home", "light"),
        ("home", "dark"),
        ("home", "ax-xl"),
        ("subs", "ax-xl"),
        ("subs", "dark"),
        ("subs", "light"),
    ]
    # Because Shot 2 ends back on light/large, no extra restore ui writes are needed in finally
    ui_writes_std = [c for c in calls if c[:3] == ["xcrun", "simctl", "ui"] and len(c) == 6]
    assert len(ui_writes_std) == 6  # (dark, light+ax-xl) on shot1 + (light+dark, large) on shot2


def test_parse_url_spec_and_url_capture_uses_openurl(tmp_path: Path) -> None:
    assert parse_url_spec("Home View:pipit://home") == ("home-view", "pipit://home")
    try:
        parse_url_spec("missing-colon")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError for invalid --url spec")

    calls: list[list[str]] = []

    def fake_run(cmd: list[str], check: bool = True):
        calls.append(cmd)
        if cmd[:3] == ["xcrun", "simctl", "ui"] and len(cmd) == 5:
            val = "light" if cmd[4] == "appearance" else "large"
            return type("R", (), {"returncode": 0, "stdout": val + "\n", "stderr": ""})()
        if cmd[:3] == ["xcrun", "simctl", "io"] and "screenshot" in cmd:
            out_path = Path(cmd[-1])
            out_path.parent.mkdir(parents=True, exist_ok=True)
            im = Image.new("RGB", (60, 120), (20, 40, 80))
            for y in range(20, 80):
                for x in range(10, 50):
                    im.putpixel((x, y), (200, 100, 50))
            im.save(out_path, format="PNG")
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    dev = SimDevice(udid="U-1", name="iPhone 18 Pro", runtime="iOS-27-3", state="Booted")
    with patch("mproof.simctl._run", side_effect=fake_run):
        shots = _capture_for_device(
            device=dev,
            bundle_id="com.example.app",
            shots=[],
            url_shots=[("home", "myapp://home"), ("settings", "myapp://settings")],
            variants=["light"],
            current_only=False,
            images_dir=tmp_path / "url",
            app_path=None,
            wait_launch=0.0,
            wait_ui=0.0,
            keep_status_bar=True,
            lossless=False,
        )
    assert [s["url"] for s in shots] == ["myapp://home", "myapp://settings"]
    assert not any(c[:3] == ["xcrun", "simctl", "terminate"] for c in calls)
    openurl_calls = [c for c in calls if c[:3] == ["xcrun", "simctl", "openurl"]]
    assert len(openurl_calls) == 2
    assert openurl_calls[0][-1] == "myapp://home"
    assert openurl_calls[1][-1] == "myapp://settings"


def test_check_stale_app_warns_when_derived_data_newer(tmp_path: Path) -> None:
    import os

    installed = tmp_path / "installed" / "Demo.app"
    installed.mkdir(parents=True)
    inst_bin = installed / "Demo"
    inst_bin.write_bytes(b"old")
    os.utime(inst_bin, (1000, 1000))

    dd_root = tmp_path / "dd"
    newer_app = dd_root / "Build" / "Products" / "Debug-iphonesimulator" / "Demo.app"
    newer_app.mkdir(parents=True)
    newer_bin = newer_app / "Demo"
    newer_bin.write_bytes(b"new")
    os.utime(newer_bin, (1120, 1120))

    fake_proc = type("R", (), {"returncode": 0, "stdout": str(installed) + "\n", "stderr": ""})()
    with patch("mproof.simctl._run", return_value=fake_proc):
        warning = check_stale_app("U-1", "com.example.demo", search_roots=[dd_root])
    assert warning is not None
    assert "120s older" in warning
    assert str(newer_app) in warning
