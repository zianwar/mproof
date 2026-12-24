# AGENTS.md: mproof

## Scope
`mproof` is a zero-config iOS visual-proof CLI (`Python >= 3.11`, managed with `uv`, single runtime dependency `pillow`). It captures iOS Simulator screenshots on a thoroughness scale (`quick` / `standard` / `full` / `auto`), outputs a thin HTML review bundle (or offline inline fallback) backed by a hosted static UI, extracts structured sections for low-token agent inspection, and optionally publishes to Cloudflare R2 via Cloudflare's `cf` CLI.

## Project Layout
- `src/mproof/cli.py` — stdlib `argparse` CLI (`capture`/`run`, `extract`, `publish`, `publish-ui`, `config`); compact JSON stdout only.
- `src/mproof/simctl.py` — dynamic iOS Simulator UDID resolution, `9:41` status bar override, single-launch live variant switching, blank-screen/frame-settle checks, guaranteed state reset.
- `src/mproof/imaging.py` — Pillow JPEG/PNG conversion, labeled contact-sheet and feedback `crops_sheet` stitching, status-bar-masked pixel diffing, scale-aware pin & drag-rectangle cropping.
- `src/mproof/autoscale.py` — zero-config `git diff` + Swift type fan-out auto-tiering.
- `src/mproof/html_bundle.py` — ~1 KB hosted-UI HTML stub (`MPROOF_UI_URL`, `schema_version: 1`), inline offline fallback, and stdlib `HTMLParser` section extractor (`#mproof-manifest`, `#mproof-feedback`).
- `src/mproof/ui/` — decoupled static review UI (`mproof.css`, `mproof.js`, `devices/*.png`), published independently via `mproof publish-ui`.
- `src/mproof/remote.py` — `run-url` parsing and lazy asset caching under `.mproof/<run-id>/`.
- `src/mproof/publish.py` — parallel Cloudflare R2 uploads via `cf r2 objects put`, plus automatic `cf cache purge` on `publish-ui` (`--zone` / `MPROOF_CF_ZONE` or inferred from `--public-url`).
- `skills/mproof/SKILL.md` — companion agent skill.
- `tests/` — `pytest` unit test suite (`uv sync --extra dev`).

## Invariants
- **Zero repo config & zero hardcoded simulators:** Never introduce per-repo YAML config or hardcode simulator model names, bundle IDs, or app-specific routes. (User-global machine defaults in `~/.config/mproof/config.json` are allowed as a fallback when `MPROOF_*` env vars are unset in non-interactive shells.)
- **Minimal dependencies:** Keep runtime dependencies limited to `pillow` (use Python stdlib for CLI parsing, HTML extraction, HTTP downloads, and concurrency).
- **Low-token agent contract:**
  - All CLI commands print compact JSON to stdout (errors as `{"error": "..."}` with non-zero exit).
  - `extract` must only parse `#mproof-manifest` / `#mproof-feedback`—never dump raw HTML.
  - Remote `run-url` fetches must stay lazy: download only `index.html` for `--manifest`/`--feedback`, and only the specific missing images needed for `--crop`, `--sheet`, `--shot`, or `--baseline`.
- **Simulator hygiene:** Every `simctl` capture must restore `appearance light`, `content_size large`, and `status_bar clear` inside `finally`.
- **HTML & UI decoupling:**
  - Always escape `</` as `<\/` inside JSON `<script>` blocks.
  - Keep `Save HTML` in `src/mproof/ui/mproof.js` serializing the clean ~1 KB stub (never the hydrated DOM) and maintain backwards compatibility with `schema_version: 1` manifests.
  - Keep `README.md` and `skills/mproof/SKILL.md` in sync whenever commands, flags, or feedback schemas change.

## Done Criteria
- Unit tests pass:
  `uv run pytest`
- Non-editable global CLI works (avoid `-e` editable installs so sandboxed app workspaces can invoke `mproof`):
  `uv tool install --force . && mproof --version`
- When modifying `simctl.py`, `imaging.py`, `html_bundle.py`, or `cli.py` capture paths, run a quick live smoke test against a booted iOS Simulator and remove any temporary `.mproof/` output afterward.
- When modifying `src/mproof/ui/*`, verify the rendered gallery (grid + lightbox + Save HTML) and run `mproof publish-ui` to publish the updated static UI bundle to Cloudflare R2 (`https://proofs.example.com/ui/latest`).

## Hard Boundaries
- Confirm with the user before publishing run bundles to live Cloudflare R2 buckets (`mproof publish`) or pushing to GitHub. (`mproof publish-ui` is pre-authorized whenever `src/mproof/ui/*` is updated.)
