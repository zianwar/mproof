---
name: mproof
description: >-
  Capture and inspect iOS Simulator visual proof with mproof using low-token
  contact sheets, thin HTML review bundles, and pin/area-crop feedback
  extraction. Use after iOS UI changes or when addressing HTML review feedback.
---

# mproof

Zero-config CLI for iOS visual proof (`mproof capture`, `mproof extract`, `mproof publish`, `mproof config`).
Do **not** run `mproof --help` or `xcrun simctl list` first—`mproof` auto-detects the bundle ID from `*.xcodeproj`, resolves booted iPhone simulators, and loads R2/UI defaults from `~/.config/mproof/config.json` (or `MPROOF_*` env vars). There is no standalone `manifest.json` file; metadata lives inside `index.html` and is read via `mproof extract`.
Run `capture`, `publish`, `config`, and remote `extract <run-url>` with `BypassSandbox: true` (simulator XPC, `~/.config`, or R2 network); local `extract <run-id>` works inside the sandbox.

1. **Choose the cheapest scale that fits the change:**
   - `--scale quick` (default): 1 booted sim, `light` — tiny text/spacing tweaks.
   - `--scale standard`: 1 booted sim, `light,dark,ax-xl` — single view/component edits.
   - `--scale full`: all booted sims, `light,dark,ax-xl` — multi-screen or shared-theme/component edits. If 3+ sims are booted and you only need compact + large, pass `--devices "17e,pro max"` (substrings or UDIDs).
   - `--scale auto`: let `mproof` choose from `git diff` + Swift type fan-out.
2. **Capture** *(key flags: `--shot "label:--arg1 --arg2"` repeatable, `--app <path/to/App.app>`, `--variants light,dark,ax-xl`, `--baseline <prev-run-id|url>`, `--append <run-id|url>`, `--out-dir <dir>`, `--publish`)*:
   - Relaunch states: `mproof capture --scale <scale> [--app <App.app>] --shot "label:--arg1 --arg2" [--publish]`
   - Already on screen (sheets/flows): `mproof capture --current --name "label" [--append <run-id>]`
3. **Inspect without reading HTML:**
   - Read only the `sheet` image (or a single shot via `mproof extract <run-id> --shot <id>`) returned in JSON. Never read `index.html`, and never dump full `--manifest` just to locate the sheet (use `mproof extract <run-id> --sheet`).
   - Share the published R2 `url` (or local `html` path) with the user.
4. **Address feedback:**
   - From a saved HTML file or run URL: `mproof extract <run-id|path/to/index.html|run-url> --feedback --crop`.
   - From feedback JSON pasted by the user (e.g. via **Copy Agent Prompt**): pipe it into `mproof extract <run-id|run-url> --feedback-json - --crop`.
   - Inspect only the returned open comments and tiny `crop_path` images, fix the code, and re-capture with `--baseline <run-id|run-url>`.
