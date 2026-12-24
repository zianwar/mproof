from pathlib import Path

from mproof.simctl import (
    detect_bundle_id,
    parse_available_iphones,
    parse_shot_spec,
    resolve_devices,
)


def test_parse_and_resolve_devices_prefers_booted_and_newest_runtime() -> None:
    payload = {
        "devices": {
            "com.apple.CoreSimulator.SimRuntime.iOS-18-0": [
                {"udid": "U-OLD", "name": "iPhone Alpha", "state": "Shutdown", "isAvailable": True},
                {"udid": "U-IPAD", "name": "iPad Test", "state": "Booted", "isAvailable": True},
            ],
            "com.apple.CoreSimulator.SimRuntime.iOS-19-2": [
                {"udid": "U-NEW-OFF", "name": "iPhone Beta", "state": "Shutdown", "isAvailable": True},
                {"udid": "U-NEW-ON", "name": "iPhone Gamma", "state": "Booted", "isAvailable": True},
                {"udid": "U-UNAVAIL", "name": "iPhone Dead", "state": "Shutdown", "isAvailable": False},
            ],
        }
    }
    devices = parse_available_iphones(payload)
    assert [d.udid for d in devices] == ["U-NEW-ON", "U-NEW-OFF", "U-OLD"]

    auto = resolve_devices("auto", available=devices, boot=False)
    assert [d.udid for d in auto] == ["U-NEW-ON"]

    all_booted = resolve_devices("all-booted", available=devices, boot=False)
    assert [d.udid for d in all_booted] == ["U-NEW-ON"]

    by_sub = resolve_devices("beta", available=devices, boot=False)
    assert [d.udid for d in by_sub] == ["U-NEW-OFF"]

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
