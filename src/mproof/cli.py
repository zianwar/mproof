"""Zero-config CLI entrypoint for mproof."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mproof.autoscale import determine_auto_scale
from mproof.html_bundle import extract_section, write_html_bundle
from mproof.imaging import build_contact_sheet, compute_diff, crop_pin_patch, crop_rect_patch
from mproof.publish import publish_run, publish_ui
from mproof.remote import ensure_remote_assets, fetch_remote_html, fetch_remote_run, is_run_url
from mproof.simctl import capture_shots, detect_bundle_id, parse_shot_spec, resolve_devices

SCALE_DEFAULTS: dict[str, tuple[str, list[str]]] = {
    "quick": ("auto", ["light"]),
    "standard": ("auto", ["light", "dark", "ax-xl"]),
    "full": ("all-booted", ["light", "dark", "ax-xl"]),
}


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def _make_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def _resolve_r2_config(
    bucket_arg: str | None,
    url_arg: str | None,
    prefix_arg: str | None,
    *,
    default_prefix: str | None = None,
    flags_hint: str = "--bucket/--public-url",
) -> tuple[str, str, str]:
    bucket = bucket_arg or os.environ.get("MPROOF_R2_BUCKET", "")
    public_url = url_arg or os.environ.get("MPROOF_R2_PUBLIC_URL", "")
    if prefix_arg is not None:
        prefix = prefix_arg
    elif default_prefix is not None:
        prefix = default_prefix
    else:
        prefix = os.environ.get("MPROOF_R2_PREFIX", "")
    if not bucket or not public_url:
        raise RuntimeError(
            f"Publishing requires {flags_hint} or MPROOF_R2_BUCKET/MPROOF_R2_PUBLIC_URL."
        )
    return bucket, public_url, prefix


def _resolve_target_html(target: str, out_dir: Path) -> tuple[Path, Path, str | None]:
    if is_run_url(target):
        return fetch_remote_html(target, out_dir)
    candidate = Path(target)
    if candidate.is_file():
        return candidate, candidate.parent, None
    if candidate.is_dir() and (candidate / "index.html").is_file():
        return candidate / "index.html", candidate, None
    run_dir = out_dir / target
    html_path = run_dir / "index.html"
    if html_path.is_file():
        return html_path, run_dir, None
    raise FileNotFoundError(f"Could not locate mproof HTML for '{target}'.")


def _cmd_capture(args: argparse.Namespace) -> int:
    cwd = Path.cwd()
    out_dir = Path(args.out_dir)

    if args.current:
        shots_spec = [(args.name or "current", [])]
    elif args.shot:
        shots_spec = [parse_shot_spec(raw) for raw in args.shot]
    else:
        shots_spec = [("home", [])]

    existing_manifest: dict[str, Any] | None = None
    existing_feedback: dict[str, Any] | None = None
    if args.append:
        if is_run_url(args.append):
            html_path, run_dir = fetch_remote_run(args.append, out_dir)
            run_id = run_dir.name
        else:
            run_id = args.append
            run_dir = out_dir / run_id
            html_path = run_dir / "index.html"
        if html_path.is_file():
            existing_manifest = extract_section(html_path, "mproof-manifest")
            existing_feedback = extract_section(html_path, "mproof-feedback")
    else:
        run_id = _make_run_id()
        run_dir = out_dir / run_id

    if args.scale is None:
        capture_scale = "quick"
        manifest_scale = existing_manifest.get("scale", "quick") if existing_manifest else "quick"
        scale_reason = (
            existing_manifest.get("scale_reason", "preserved from appended run")
            if existing_manifest
            else "explicit"
        )
    elif args.scale == "auto":
        capture_scale, scale_reason = determine_auto_scale(cwd, len(shots_spec))
        manifest_scale = capture_scale
    else:
        capture_scale = args.scale
        manifest_scale = args.scale
        scale_reason = "explicit"

    default_devices, default_variants = SCALE_DEFAULTS[capture_scale]
    device_spec = args.devices or default_devices
    variants = (
        [v.strip() for v in args.variants.split(",") if v.strip()]
        if args.variants
        else default_variants
    )

    bundle_id = args.bundle or (None if args.current else detect_bundle_id(cwd))
    if not args.current and not bundle_id:
        raise RuntimeError(
            "Could not auto-detect bundle ID from *.xcodeproj. Pass --bundle <id> or --current."
        )

    devices = resolve_devices(device_spec)

    images_dir = run_dir / "images"
    app_path = Path(args.app).expanduser() if args.app else None
    captured = capture_shots(
        devices=devices,
        bundle_id=bundle_id,
        shots=shots_spec,
        variants=variants,
        current_only=args.current,
        images_dir=images_dir,
        app_path=app_path,
        wait_launch=args.wait_launch,
        wait_ui=args.wait_ui,
        keep_status_bar=args.keep_status_bar,
        lossless=args.lossless,
    )

    diff_summary: dict[str, float] = {}
    if args.baseline:
        base_html, base_dir, base_url = _resolve_target_html(args.baseline, out_dir)
        base_manifest = extract_section(base_html, "mproof-manifest")
        base_by_id = {s["id"]: s for s in base_manifest.get("shots", [])}
        if base_url:
            needed = [
                base_by_id[s["id"]]["image"]
                for s in captured
                if s["id"] in base_by_id and base_by_id[s["id"]].get("image")
            ]
            ensure_remote_assets(base_url, base_dir, needed)
        for shot in captured:
            base_shot = base_by_id.get(shot["id"])
            if not base_shot:
                continue
            base_img = base_dir / base_shot["image"]
            cur_img = run_dir / shot["image"]
            if not base_img.is_file() or not cur_img.is_file():
                continue
            baseline_copy = run_dir / "images" / f"baseline-{shot['id']}{base_img.suffix}"
            shutil.copy2(base_img, baseline_copy)
            shot["baseline_image"] = f"images/{baseline_copy.name}"
            diff_out = run_dir / "images" / f"diff-{shot['id']}.png"
            pct = compute_diff(cur_img, base_img, diff_out)
            shot["diff_pct"] = pct
            diff_summary[shot["id"]] = pct
            if pct > 0.05 and diff_out.is_file():
                shot["diff_image"] = f"images/{diff_out.name}"

    all_shots = list(existing_manifest.get("shots", [])) if existing_manifest else []
    by_id = {s["id"]: i for i, s in enumerate(all_shots)}
    for shot in captured:
        if shot["id"] in by_id:
            all_shots[by_id[shot["id"]]] = shot
        else:
            all_shots.append(shot)

    sheet_rel = build_contact_sheet(all_shots, run_dir)
    manifest: dict[str, Any] = {
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "bundle_id": bundle_id,
        "scale": manifest_scale,
        "scale_reason": scale_reason,
        "baseline": args.baseline,
        "sheet": sheet_rel,
        "shots": all_shots,
    }
    ui_url = None if args.inline_ui else (args.ui_url or os.environ.get("MPROOF_UI_URL") or None)
    html_path = write_html_bundle(run_dir, manifest, feedback=existing_feedback, ui_url=ui_url)

    url: str | None = None
    if args.publish:
        bucket, public_url, prefix = _resolve_r2_config(
            args.r2_bucket,
            args.r2_url,
            args.r2_prefix,
            flags_hint="--r2-bucket/--r2-url",
        )
        pub = publish_run(run_dir, bucket=bucket, public_url=public_url, prefix=prefix)
        url = pub["url"]

    payload: dict[str, Any] = {
        "run_id": run_id,
        "scale": manifest_scale,
        "scale_reason": scale_reason,
        "html": str(html_path),
        "sheet": str(run_dir / sheet_rel) if sheet_rel else None,
        "shots": [s["id"] for s in all_shots],
    }
    if diff_summary:
        payload["diff_summary"] = diff_summary
    if url:
        payload["url"] = url
    _emit(payload)
    return 0


def _cmd_extract(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    html_path, run_dir, base_url = _resolve_target_html(args.target, out_dir)
    manifest = extract_section(html_path, "mproof-manifest")

    if args.sheet:
        sheet_rel = manifest.get("sheet", "")
        if base_url and sheet_rel:
            ensure_remote_assets(base_url, run_dir, [sheet_rel])
        _emit({"run_id": manifest["run_id"], "sheet": str(run_dir / sheet_rel) if sheet_rel else None})
        return 0

    if args.shot:
        match = next((s for s in manifest.get("shots", []) if s["id"] == args.shot), None)
        if match is None:
            raise RuntimeError(f"Shot '{args.shot}' not found in {manifest['run_id']}.")
        if base_url and match.get("image"):
            ensure_remote_assets(base_url, run_dir, [match["image"]])
        result = dict(match)
        result["image_path"] = str(run_dir / match["image"])
        _emit(result)
        return 0

    if args.feedback:
        fb = extract_section(html_path, "mproof-feedback")
        comments = list(fb.get("comments", []))
        if args.status == "open":
            comments = [c for c in comments if c.get("status", "open") != "resolved"]

        if args.crop:
            shots_by_id = {s["id"]: s for s in manifest.get("shots", [])}
            if base_url:
                needed_imgs = [
                    shots_by_id[c["shot_id"]]["image"]
                    for c in comments
                    if (isinstance(c.get("rect"), dict) or (c.get("x") is not None and c.get("y") is not None))
                    and c.get("shot_id") in shots_by_id
                    and shots_by_id[c["shot_id"]].get("image")
                ]
                ensure_remote_assets(base_url, run_dir, needed_imgs)
            fallback_dir = out_dir / fb.get("run_id", manifest["run_id"])
            for c in comments:
                has_rect = isinstance(c.get("rect"), dict)
                has_pin = c.get("x") is not None and c.get("y") is not None
                if not has_rect and not has_pin:
                    continue
                shot = shots_by_id.get(c.get("shot_id", ""))
                if not shot:
                    continue
                img_path = run_dir / shot["image"]
                if not img_path.is_file():
                    img_path = fallback_dir / shot["image"]
                if not img_path.is_file():
                    continue
                crop_out = run_dir / "images" / "crops" / f"{c['id']}-{shot['id']}.png"
                if has_rect:
                    crop_rect_patch(img_path, c["rect"], crop_out)
                else:
                    crop_pin_patch(img_path, float(c["x"]), float(c["y"]), crop_out)
                c["crop_path"] = str(crop_out)

        _emit({"run_id": fb.get("run_id", manifest["run_id"]), "comments": comments})
        return 0

    # Default or --manifest
    _emit(manifest)
    return 0


def _cmd_publish(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    _, run_dir, _ = _resolve_target_html(args.target, out_dir)
    bucket, public_url, prefix = _resolve_r2_config(args.bucket, args.public_url, args.prefix)
    _emit(publish_run(run_dir, bucket=bucket, public_url=public_url, prefix=prefix))
    return 0


def _cmd_publish_ui(args: argparse.Namespace) -> int:
    bucket, public_url, prefix = _resolve_r2_config(
        args.bucket, args.public_url, args.prefix, default_prefix="ui/latest"
    )
    zone = args.zone or os.environ.get("MPROOF_CF_ZONE") or None
    _emit(publish_ui(bucket=bucket, public_url=public_url, prefix=prefix, zone=zone))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mproof", description="Zero-config iOS visual-proof CLI.")
    sub = parser.add_subparsers(dest="command", required=True)

    cap = sub.add_parser("capture", aliases=["run"], help="Capture iOS Simulator proof bundle.")
    cap.add_argument("--scale", choices=["quick", "standard", "full", "auto"], default=None)
    cap.add_argument("--devices", help="auto | all-booted | comma-separated UDID/name substrings")
    cap.add_argument("--variants", help="Comma-separated: light,dark,ax-l,ax-xl,ax-xxl,dark-ax-xl")
    cap.add_argument("--shot", action="append", help='Repeatable: "name:--arg1 --arg2"')
    cap.add_argument("--current", action="store_true", help="Capture current screen without relaunching")
    cap.add_argument("--name", help="Label for --current capture")
    cap.add_argument("--bundle", help="App bundle ID (auto-detected from *.xcodeproj if omitted)")
    cap.add_argument("--app", help="Optional .app path to install before capture")
    cap.add_argument("--baseline", help="Prior run-id, HTML path, or run-url for pixel diff & slider")
    cap.add_argument("--append", help="Append shots into an existing run-id or run-url")
    cap.add_argument("--out-dir", default=".mproof", help="Root output directory (default: .mproof)")
    cap.add_argument("--wait-launch", type=float, default=1.0)
    cap.add_argument("--wait-ui", type=float, default=0.9)
    cap.add_argument("--keep-status-bar", action="store_true")
    cap.add_argument("--lossless", action="store_true")
    cap.add_argument("--ui-url", help="Hosted UI base URL (default: MPROOF_UI_URL env var)")
    cap.add_argument("--inline-ui", action="store_true", help="Inline CSS/JS for offline single-file HTML")
    cap.add_argument("--publish", action="store_true")
    cap.add_argument("--r2-bucket")
    cap.add_argument("--r2-url")
    cap.add_argument("--r2-prefix")
    cap.set_defaults(func=_cmd_capture)

    ext = sub.add_parser("extract", help="Extract manifest, feedback, or image paths without reading HTML.")
    ext.add_argument("target", help="Run ID in .mproof/, local index.html path, or remote run URL")
    ext.add_argument("--out-dir", default=".mproof")
    ext.add_argument("--manifest", action="store_true")
    ext.add_argument("--feedback", action="store_true")
    ext.add_argument("--crop", action="store_true")
    ext.add_argument("--status", choices=["open", "all"], default="open")
    ext.add_argument("--shot", help="Return metadata and path for a single shot ID")
    ext.add_argument("--sheet", action="store_true", help="Return contact sheet path")
    ext.set_defaults(func=_cmd_extract)

    pub = sub.add_parser("publish", help="Upload a run bundle to Cloudflare R2 via cf.")
    pub.add_argument("target", help="Run ID in .mproof/ or path to run folder/index.html")
    pub.add_argument("--out-dir", default=".mproof")
    pub.add_argument("--bucket")
    pub.add_argument("--public-url")
    pub.add_argument("--prefix")
    pub.set_defaults(func=_cmd_publish)

    pub_ui = sub.add_parser("publish-ui", help="Upload static UI assets (mproof.css/js) to Cloudflare R2 via cf.")
    pub_ui.add_argument("--bucket")
    pub_ui.add_argument("--public-url")
    pub_ui.add_argument("--prefix", default=None, help="R2 prefix for UI assets (default: ui/latest)")
    pub_ui.add_argument("--zone", default=None, help="Cloudflare zone for cache purge (inferred from public-url)")
    pub_ui.set_defaults(func=_cmd_publish_ui)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        code = args.func(args)
    except Exception as exc:
        _emit({"error": str(exc)})
        sys.exit(1)
    sys.exit(code)


if __name__ == "__main__":
    main()
