from pathlib import Path

from mproof.simctl import (
    detect_bundle_id,
    parse_available_iphones,
    parse_shot_spec,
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
