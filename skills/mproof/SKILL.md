---
name: mproof
description: >-
  Capture and inspect iOS Simulator visual proof with mproof using low-token
  contact sheets, self-contained HTML review bundles, and pin-crop feedback
  extraction. Use after iOS UI changes or when addressing HTML review feedback.
---

# mproof

Zero-config CLI for iOS visual proof (`mproof capture`, `mproof extract`, `mproof publish`).

1. **Choose the cheapest scale that fits the change:**
   - `--scale quick` (default): 1 booted sim, `light` — tiny text/spacing tweaks.
   - `--scale standard`: 1 booted sim, `light,dark,ax-xl` — single view/component edits.
   - `--scale full`: all booted sims, `light,dark,ax-xl` — multi-screen or shared-theme/component edits.
   - `--scale auto`: let `mproof` choose from `git diff` + Swift type fan-out.
2. **Capture:**
   - Relaunch states: `mproof capture --scale <scale> --shot "label:--arg1 --arg2"` (repeatable).
   - Already on screen (sheets/flows): `mproof capture --current --name "label" [--append <run-id>]`.
   - Regression comparison: add `--baseline <prev-run-id>`.
3. **Inspect without reading HTML:**
   - Read only the `sheet` image (or a single `--shot` image) returned in JSON. Never read `index.html`.
   - Share the `html` path (or R2 `url` if published with `--publish`) with the user.
4. **Address feedback:**
   - Run `mproof extract <run-id|path/to/index.html|run-url> --feedback --crop` (remote run URLs are auto-cached locally under `.mproof/<run-id>/`).
   - Inspect the returned open comments and tiny `crop_path` images, fix the code, and re-capture with `--baseline <run-id|run-url>`.
