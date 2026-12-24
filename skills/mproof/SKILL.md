---
name: mproof
description: >-
  Capture and inspect iOS Simulator visual proof with mproof using low-token
  contact sheets, thin HTML review bundles, and pin/area-crop feedback
  extraction. Use after iOS UI changes or when addressing HTML review feedback.
---

# mproof

Zero-config CLI for iOS visual proof (`mproof capture`, `mproof extract`, `mproof publish`, `mproof config`).
Do **not** run `mproof --help` or `xcrun simctl list` first—`mproof` auto-detects the bundle ID from `*.xcodeproj`, defaults to the latest standard iPhone Pro simulator (e.g. `iPhone 18 Pro`, or `default_device` in `~/.config/mproof/config.json`), and loads R2/UI defaults from `~/.config/mproof/config.json` (or `MPROOF_*` env vars). There is no standalone `manifest.json` file; metadata lives inside `index.html` and is read via `mproof extract`.
Run `capture`, `publish`, and `config` with `BypassSandbox: true` (simulator XPC, `~/.config`, or R2 network). Try `extract` inside the sandbox first—even with a `<run-url>`, it reads `.mproof/<run-id>/` locally with zero network calls when cached; only pass `BypassSandbox: true` if it must download a missing remote run.

1. **Default to fast single-device iteration unless validating broadly:**
   - `--scale quick` (**default**): 1 device (latest standard `iPhone Pro`, e.g. `iPhone 18 Pro`), `light` only — use this for normal iteration, multi-screen checks, and feedback fixes.
   - `--scale standard`: 1 device (latest `iPhone Pro`), `light,dark,ax-xl` — when explicitly checking Dark Mode or Dynamic Type.
   - `--scale full`: all booted sims, `light,dark,ax-xl` — reserve for **final validation** or when the user asks for multi-device/font verification (pass `--devices "17e,18 pro,18 pro max"` to target specific sims).
   - `--scale auto`: let `mproof` choose from `git diff` + Swift type fan-out.
2. **Capture** *(key flags: `--shot "label:--arg1 --arg2"` repeatable, `--url "label:scheme://path"` repeatable warm-app deep-links, `--app <path/to/App.app>`, `--devices <spec>`, `--variants light,dark,ax-xl`, `--baseline <prev-run-id|url>`, `--append <run-id|url>`, `--out-dir <dir>`, `--publish`)*:
   - Fast iteration (default): `mproof capture [--app <App.app>] --shot "label:--arg1 --arg2" [--publish]`
   - Warm-app deep-links (5–10× faster multi-screen when the app supports a URL scheme): `mproof capture --url "home:myapp://home" --url "settings:myapp://settings"`
   - Already on screen (sheets/flows): `mproof capture --current --name "label" [--append <run-id>]`
3. **Inspect without reading HTML:**
   - Read only the `changed_sheet` (if returned with `--baseline` when a subset changed) or `sheet` image (or a single shot via `mproof extract <run-id> --shot <id>`) returned in JSON. Never read `index.html`, and never dump full `--manifest` just to locate the sheet (use `mproof extract <run-id> --sheet`).
   - Check `warnings` in JSON (e.g., stale installed simulator `.app` vs a newer build in DerivedData).
   - Share the published R2 `url` (or local `html` path) with the user.
4. **Address feedback:**
   - From a saved HTML file or run URL: `mproof extract <run-id|path/to/index.html|run-url> --feedback --crop`.
   - From feedback JSON pasted by the user (e.g. via **Copy Agent Prompt**): pipe it into `mproof extract <run-id|run-url> --feedback-json - --crop` (works inside the sandbox when cached locally).
   - Read the single labeled `crops_sheet` image first (falls back to individual `crop_path` for zooming in, or `image_path` for shot-level comments). Use returned `shot_specs` to re-capture affected screens with `--baseline <run-id|run-url>`.
