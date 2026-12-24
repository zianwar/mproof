# mproof

**Zero-config iOS visual-proof CLI** for humans and coding agents.

Capture iOS Simulator screenshots on a thoroughness scale (`quick` → `standard` → `full` / `auto`), review them in a fast interactive gallery, draw pins or red rectangles on anything that needs work, and hand structured, cropped feedback back to your coding agent in one click—without burning context tokens.

![mproof walkthrough demo](docs/images/demo.gif)

> **Watch the full HD walkthrough video (18.8s, 1440×956 H.264):** [`docs/demo.mp4`](docs/demo.mp4)

---

## How It Works

1. **Capture** — Run `mproof capture` in any iOS repo. No YAML config, no hardcoded simulators: it auto-detects your bundle ID from `*.xcodeproj`, defaults to the latest standard iPhone Pro simulator (e.g. `iPhone 18 Pro`), normalizes the status bar to `9:41`, waits for animations to settle, and captures `light`, `dark`, and Dynamic Type (`ax-xl`) on a **single app launch**.
2. **Review** — Open the generated HTML gallery (locally or on Cloudflare R2). Pick a device from the left sidebar (with accurate device PNG icons), filter by `Screen × Variant`, step through screens on that device with `←`/`→`, flip variants in place (`1–9`), compare before/after changes, and click to drop a **pin** or drag a **red rectangle** on any bug.
3. **Fix with minimal tokens** — Click **Copy Agent Prompt** (in the header or lightbox sidebar) and paste it to your agent. Your agent reads **only** the aligned contact sheet (`sheet.jpg`) or a single labeled `crops_sheet` around your pins/rectangles—never the raw HTML.

---

## Quick Start

**Requirements:** macOS with Xcode (`xcrun simctl`), [`uv`](https://docs.astral.sh/uv/) (Python `>= 3.11`), and optionally [`cf`](https://developers.cloudflare.com/cf/) (`npm install -g cf@latest`) for Cloudflare R2 publishing.

```bash
# Install globally
uv tool install git+https://github.com/zianwar/mproof.git

# Or from a local clone
uv tool install /path/to/mproof

# Verify
mproof --version
```

Capture your first proof bundle inside any iOS project:

```bash
# 1. Fast sanity check (~1.5s, 1 booted simulator, Light Mode)
mproof capture --shot "home:--demo-seed"

# 2. Single screen across Light, Dark, and AX-XL (~4s, 1 launch)
mproof capture --scale standard --shot "home:--demo-seed"
```

Every command outputs compact JSON to stdout:

```json
{
  "run_id": "20261224-074322",
  "scale": "standard",
  "scale_reason": "explicit",
  "html": ".mproof/20261224-074322/index.html",
  "sheet": ".mproof/20261224-074322/images/sheet.jpg",
  "shots": ["home-iphone-17e-light", "home-iphone-17e-dark", "home-iphone-17e-ax-xl"]
}
```

To update later: `uv tool upgrade mproof` (or `uv tool install --force /path/to/mproof` from a local clone).

---

## Pick Your Scale (`--scale`)

Match capture cost to the size of your change, or pass `--scale auto`:

| Scale | Devices | Variants | Typical Speed | Best For |
| :--- | :--- | :--- | :--- | :--- |
| **`quick`** *(default)* | Latest `iPhone Pro` (1 sim) | `light` | ~1.5s | Fast day-to-day iteration, multi-screen checks, feedback fixes |
| **`standard`** | Latest `iPhone Pro` (1 sim) | `light`, `dark`, `ax-xl` | ~4–5s | Checking Dark Mode & Dynamic Type on one device |
| **`full`** | All booted iPhones | `light`, `dark`, `ax-xl` | ~15–45s | Final validation across multiple form factors & font sizes |
| **`auto`** | Adaptive | Adaptive | Adaptive | Inspects `git diff` + Swift type fan-out to pick the right tier |

> **Tip:** Override the default single device anytime with `mproof config --device "18 pro"` (or per-run `--devices "17e,18 pro,18 pro max"`).

---

## Visual Tour

### 1. Aligned Contact Sheet for Instant Inspection

Instead of forcing an agent (or human) to open 12–30 separate PNGs, `mproof` stitches shots into a single row-aligned `images/sheet.jpg` grouped by `(screen, device, variant)` with color-coded `LIGHT` / `DARK` / `AX-XL` badges (and `Δ diff%` pills when comparing against `--baseline`):

![Aligned 6-column contact sheet across Light, Dark, and AX-XL on compact and Pro Max simulators](docs/images/contact-sheet.jpg)

### 2. Device-Grouped Gallery, Left Device Sidebar & Light/Dark Theme

Open `index.html` (or its published R2 URL) to browse screenshots grouped by device: pick a device from the left sidebar (with accurate hardware PNG icons and open-comment counts), toggle **Light / Dark mode** from the header (follows system preference and persists), and filter that device's screens by `Screen`, `Variant`, `💬 Commented`, and `Δ Changed`:

![Device-grouped mproof HTML review gallery with left device sidebar and PNG device icons](docs/images/gallery-grid.png)

### 3. Keyboard-First Lightbox & Area Annotations

Click any card to open the lightbox:
- Navigate screens **within the active device** using **`←` / `→`** (or the toolbar screen switcher) without accidentally jumping into another device; flip variants in place with keys **`1–9`**.
- Compare against `--baseline` with **Slider**, **Side-by-Side**, or **Diff** modes.
- **Click** to drop a numbered pin or **press & drag** to highlight a rectangle, pick **🐛 Fix** or **✨ Polish**, press **`⌘↵`** to add, and click **Copy Agent Prompt** right from the sidebar footer (close anytime via the top-right **`×`** button or **`Esc`**).

![Lightbox modal showing in-place switchers, red rectangle annotation, and feedback sidebar](docs/images/gallery-lightbox.png)

### 4. One-Click Agent Handoff & Cropped Patches

Click **Copy Agent Prompt** in the header or lightbox sidebar footer (no HTML download needed) and paste it to your agent. Your agent pipes the compact feedback JSON straight into `mproof extract --feedback-json - --crop`, which runs offline against `.mproof/<run-id>/` when cached locally (or lazily downloads only the referenced shots from R2), stitches multi-comment crops into a single labeled **`crops_sheet`** (`images/crops/sheet.jpg`), attaches coarse **`region`** hints + shot-level **`image_path`**s, and returns affected **`shot_specs`** for `--baseline` re-capture:

```bash
mproof extract https://proofs.example.com/mproof/20261224-074322/index.html --feedback-json - --crop <<'EOF'
{"run_id":"20261224-074322","comments":[{"id":"c2","shot_id":"calendar-iphone-18-pro-max-ax-xl","rect":{"x":0.04,"y":0.77,"w":0.92,"h":0.15},"tag":"fix","note":"Tomorrow pill truncates at AX-XL — allow flexible width"}]}
EOF
```

| Pin Crosshair Crop (`pin-crop.png`) | Drag-Rectangle Area Crop (`rect-crop.png`) |
| :---: | :---: |
| <img src="docs/images/pin-crop.png" alt="Cropped crosshair patch around a review pin" width="220" /> | <img src="docs/images/rect-crop.png" alt="Cropped red-outline patch around a drag-selected AX-XL truncation bug" width="420" /> |

*(Prefer offline files? Click **Save HTML** to download `<run-id>-feedback.html` and run `mproof extract path/to/<run-id>-feedback.html --feedback --crop`.)*

---

## Everyday Workflows

### Multi-screen capture + before/after regression diff

```bash
mproof capture --scale full --devices "17e,pro max" \
  --baseline 20261224-074322 \
  --shot "empty-home:--demo-empty" \
  --shot "calendar:--demo-seed --tab-calendar" \
  --shot "filter-sheet:--demo-seed --tab-subscriptions --open-filter" \
  --shot "netflix-detail:--demo-seed --tab-subscriptions --open-preset netflix"
```

`--baseline` accepts a local run ID, an `index.html` path, or a published R2 URL. Unchanged shots skip baseline/diff duplication; changed shots hardlink `images/baseline-*.jpg` locally and emit JPEG diff overlays (`images/diff-*.jpg`) plus a focused `changed_sheet` when only a subset changed.

### Warm-app deep-link capture (`--url`)

If your app supports a debug URL scheme, capture multiple screens without cold-relaunching between them via `xcrun simctl openurl`:

```bash
mproof capture \
  --url "home:myapp://home" \
  --url "settings:myapp://settings"
```

### Append an interactive sheet or Maestro screen (`--current --append`)

Navigate to any state manually or with UI automation, snap what's already on screen, and append it into an existing run without losing prior shots, feedback, or metadata:

```bash
mproof capture --current --name "paywall-sheet" --scale standard --append 20261224-074322
```

### Share via Cloudflare R2 + decoupled hosted UI (optional)

Authenticate once with `cf auth login`, save your user-global defaults once via `mproof config` (works seamlessly in non-interactive agent shells too), and publish the static UI bundle once:

```bash
# 1. Save machine defaults in ~/.config/mproof/config.json
mproof config \
  --bucket my-proofs \
  --public-url https://proofs.example.com \
  --prefix mproof \
  --ui-url https://proofs.example.com/ui/latest

# 2. Publish the static UI bundle (auto-purges Cloudflare CDN cache)
mproof publish-ui

# 3. Capture + publish in one command (subsequent re-publishes skip unchanged files!)
mproof capture --scale standard --shot "calendar:--demo-seed --tab-calendar" --publish
```

When `ui_url` (or `MPROOF_UI_URL`) is configured, every run's `index.html` is a thin stub referencing your hosted `mproof.css` and `mproof.js`—so UI upgrades automatically apply to every existing run. Pass `--inline-ui` anytime for a single-file offline HTML bundle.

---

## Command Reference

<details>
<summary><strong><code>mproof capture</code></strong> (alias: <code>mproof run</code>) — Capture screenshots & build bundle</summary>

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--scale` | `quick` | `quick`, `standard`, `full`, or `auto` |
| `--shot "name:args"` | `home` | Repeatable screen label + launch arguments |
| `--current` | off | Capture what is currently on screen without relaunching |
| `--name` | `current` | Label for `--current` captures |
| `--devices` | from scale | `auto` (latest `iPhone Pro`), `booted`, `all-booted`, or comma-separated UDIDs / name substrings |
| `--variants` | from scale | Comma-separated: `light`, `dark`, `ax-l`, `ax-xl`, `ax-xxl`, `dark-ax-xl` |
| `--bundle` | auto-detect | Override app bundle ID (auto-detected from `*.xcodeproj`) |
| `--app` | none | Optional `.app` bundle path to install before capturing |
| `--baseline` | none | Prior run ID, HTML path, or R2 URL for pixel diff & compare modes |
| `--append` | none | Append shots into an existing run ID or R2 URL |
| `--out-dir` | `.mproof` | Output root directory |
| `--wait-launch` | `1.0` | Initial seconds after launch before frame-settle check |
| `--wait-ui` | `0.9` | Seconds after live appearance / Dynamic Type change |
| `--keep-status-bar` | off | Skip `9:41` status bar override |
| `--lossless` | off | Save full-res PNGs instead of quality-88 JPEGs |
| `--ui-url` | config / env | Hosted UI base URL (falls back to inline UI if unset) |
| `--inline-ui` | off | Inline CSS/JS into `index.html` for offline viewing |
| `--publish` | off | Upload the bundle to Cloudflare R2 after capture (validated up front) |
| `--r2-bucket` / `--r2-url` / `--r2-prefix` | config / env | Per-command R2 overrides when `--publish` is set |

</details>

<details>
<summary><strong><code>mproof extract &lt;run-id|index.html|run-url&gt;</code></strong> — Low-token extraction for agents</summary>

| Flag | Description |
| :--- | :--- |
| `--manifest` | Extract `#mproof-manifest` JSON (default if no other flag is passed) |
| `--sheet` | Return only the contact sheet image path (lazily fetches from R2 if needed) |
| `--shot <shot-id>` | Return metadata and local image path for one shot |
| `--feedback` | Extract feedback comments from `#mproof-feedback` |
| `--feedback-json` | Supply external feedback JSON string, `@file.json`, or `-` (stdin) |
| `--crop` | With `--feedback` / `--feedback-json`, save scale-aware crops + labeled `crops_sheet` in `images/crops/`, `region` hints, shot-level `image_path`, and `shot_specs` |
| `--status open\|all` | Filter feedback comments (`open` by default) |
| `--out-dir` | Local cache / lookup root (default: `.mproof`) |

</details>

<details>
<summary><strong><code>mproof publish</code>, <code>mproof publish-ui</code>, & <code>mproof config</code></strong> — R2 hosting & defaults</summary>

- **`mproof publish <run-id|path>`** — Uploads `index.html` and `images/*` (excluding `images/crops/`) in parallel via `cf r2 objects put`, automatically skipping files unchanged since the last publish (`--bucket`, `--public-url`, `--prefix`, `--force`).
- **`mproof publish-ui`** — Uploads `src/mproof/ui/mproof.{css,js}` and `devices/*.png` to R2 (default prefix: `ui/latest`) and purges Cloudflare CDN cache via `cf cache purge` (`--bucket`, `--public-url`, `--prefix`, `--zone`).
- **`mproof config`** — View or update `~/.config/mproof/config.json` defaults (`--bucket`, `--public-url`, `--prefix`, `--ui-url`, `--zone`, `--device`; pass `""` to clear a key).

</details>

---

## Using `mproof` with Coding Agents

A compact companion skill is included at [`skills/mproof/SKILL.md`](skills/mproof/SKILL.md). Symlink or copy it into your global agent skills directory (e.g. `~/.agents/skills/mproof`) so agents automatically:
1. Pick the cheapest `--scale` for each change without probing `--help` or `simctl list`.
2. Inspect only `sheet.jpg` (never `index.html` or raw manifests).
3. Use `mproof extract ... --feedback-json - --crop` when addressing your review pins and rectangles.

---

## Bundle Layout & Development

Add `.mproof/` to your app repository's `.gitignore`. Each run is self-contained under `.mproof/<run-id>/`:

```text
.mproof/20261224-074322/
├── index.html                           # Thin hosted-UI stub (or offline inline HTML) + embedded JSON
└── images/
    ├── sheet.jpg                        # Row-aligned contact sheet (when 2+ shots)
    ├── calendar-iphone-17e-light.jpg
    ├── baseline-*.jpg                   # Self-contained baseline copies (when --baseline is used)
    ├── diff-*.png                       # Highlight overlays (when --baseline detects >0.05% change)
    └── crops/                           # Generated on demand by `mproof extract ... --crop`
```

Run tests locally:

```bash
uv sync --extra dev
uv run pytest
```
