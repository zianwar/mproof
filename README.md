# mproof

**Zero-config iOS visual-proof CLI** for humans and coding agents.

`mproof` captures iOS Simulator screenshots on a thoroughness scale (`quick` → `standard` → `full` / `auto`), outputs a **thin HTML review bundle** (~1 KB stub backed by a hosted static UI, or an offline inline single-file fallback) with separate compressed images, lets you drop pins or drag-rectangle comments directly on screenshots, and gives agents a **low-token extraction interface** so they never read raw HTML into context.

![mproof interactive HTML review gallery](docs/images/gallery-grid.png)

---

## Why `mproof`?

- **Zero YAML config & zero hardcoded simulators.** Works in any iOS project out of the box—auto-detects your app's bundle ID from `*.xcodeproj` and dynamically resolves booted/available iPhones to exact UDIDs.
- **Fast & cheap by default.** A small copy or spacing tweak takes ~1.5s on 1 booted simulator. Escalate to Light/Dark/AX-XL (`--scale standard`) or all booted devices (`--scale full`) only when the change warrants it—or let `--scale auto` decide from `git diff` + Swift type fan-out.
- **Single-launch variant switching.** Captures `light`, `dark`, and Dynamic Type (`ax-xl`, etc.) on one app launch without restarting the simulator or app, and always restores simulator appearance/text size/status bar afterward.
- **Deterministic captures.** Overrides the status bar to `9:41` (100% battery, full bars) and waits for blank launch screens and zoom transitions to settle before snapping.
- **Built for the human ↔ agent review loop.** Drop numbered pins on screenshots in the browser, save the updated `index.html`, and let your agent pull **only** open comments + cropped patches around each pin.
- **Optional Cloudflare R2 sharing.** Publish any run folder in parallel with Cloudflare's `cf` CLI for remote review or PR links.

---

## Requirements & Installation

- **macOS** with Xcode Command Line Tools (`xcrun simctl`)
- **[`uv`](https://docs.astral.sh/uv/)** (Python `>= 3.11`)
- *(Optional)* **[`cf`](https://developers.cloudflare.com/cf/)** (`npm install -g cf@latest`) for Cloudflare R2 uploads

Install globally with `uv`:

```bash
# From a local clone (editable)
uv tool install -e /path/to/mproof

# Or directly from Git
uv tool install git+https://github.com/zianwar/mproof.git
```

Verify installation or update later:

```bash
mproof --help

# Update editable local install
cd /path/to/mproof && git pull

# Update git install
uv tool upgrade mproof
```

---

## The Thoroughness Scale (`--scale`)

Choose the cheapest level of proof that matches your change, or pass `--scale auto`:

| Scale | Devices | Variants | Typical Speed | Best For |
| :--- | :--- | :--- | :--- | :--- |
| **`quick`** *(default)* | 1 booted iPhone | `light` | ~1.5s | Copy tweaks, padding adjustments, quick sanity checks |
| **`standard`** | 1 booted iPhone | `light`, `dark`, `ax-xl` *(1 launch)* | ~4–5s | Single view or component layout edits |
| **`full`** | All booted iPhones | `light`, `dark`, `ax-xl` | ~10–15s | Multi-screen tasks, shared components, theme/design-system changes |
| **`auto`** | Computed | Computed | Adaptive | Inspects `git diff` + Swift symbol fan-out to pick `quick`, `standard`, or `full` |

> **How `--scale auto` works (zero config):** `mproof` checks `git diff --numstat` and extracts top-level Swift `struct`/`enum`/`class`/`actor` names from modified non-test `.swift` files. If a modified type (like a theme or shared row component) is referenced by 3+ other Swift files, or 3+ UI files/shots are involved, it automatically escalates to `full`. Small single-file edits stay at `quick`.

---

## Workflows & Examples

### 1. Quick single-shot check (~1.5s)

```bash
mproof capture --shot "home:--demo-seed"
```

Every command outputs compact JSON to stdout so agents spend minimal tokens:

```json
{
  "run_id": "20261224-040547",
  "scale": "quick",
  "scale_reason": "explicit",
  "html": ".mproof/20261224-040547/index.html",
  "sheet": ".mproof/20261224-040547/images/home-iphone-18-pro-max-light.jpg",
  "shots": ["home-iphone-18-pro-max-light"]
}
```

### 2. Single-screen Light, Dark & Dynamic Type (`--scale standard`)

Captures all three variants on a **single app launch** and stitches them into one labeled `images/sheet.jpg` so an agent can inspect everything in **one image read**:

```bash
mproof capture --scale standard --shot "home:--demo-seed"
```

![Stitched Light, Dark, and AX-XL contact sheet](docs/images/contact-sheet.jpg)

### 3. Multi-screen & cross-device regression diff (`--scale full --baseline`)

Runs all booted simulators in parallel, compares each matching shot against a previous run (masking the status bar), generates diff overlays, and enables the interactive **Before / After** slider in `index.html`:

```bash
mproof capture --scale full --baseline 20261224-040547 \
  --shot "home:--demo-seed" \
  --shot "subs:--demo-seed --tab-subscriptions" \
  --shot "cal:--demo-seed --tab-calendar"
```

### 4. Capture interactive sheets, modals, or Maestro flows (`--current --append`)

Navigate to any state manually (or via Maestro / UI automation), snap what is already on screen without relaunching, and append it into an existing proof bundle:

```bash
mproof capture --current --name "paywall-sheet" --scale standard --append 20261224-040547
```

`mproof` adds the new shots into `.mproof/20261224-040547/`, preserves any existing feedback, and rebuilds both `images/sheet.jpg` and `index.html`.

### 5. Human review → agent feedback loop

1. Open `.mproof/<run-id>/index.html` in your browser (or share a deep link like `index.html?shot=<shot-id>`).
2. Click any screenshot to open the lightbox, click to drop a pin or press-and-drag to draw a rectangle area, choose **🐛 Fix** or **✨ Polish**, and add your note (`Esc` clears the active selection first, then closes the lightbox).
3. Click **Save HTML** (downloads `index.html` with your comments embedded) or **Copy Feedback JSON**.

![Lightbox review modal with pinned feedback](docs/images/gallery-lightbox.png)

4. Point your agent at the run ID, saved HTML file, or published run URL—it runs `mproof extract` (auto-downloading only `index.html` and the specific images needed for `--crop` into `.mproof/<run-id>/`) to pull **only open comments** plus cropped crosshair or rectangle-highlight patches (never reading the HTML file itself):

```bash
mproof extract .mproof/20261224-040547/index.html --feedback --crop
# Or directly from a published R2 run URL (cached locally automatically):
mproof extract https://proofs.example.com/mproof/20261224-040547/index.html --feedback --crop
```

```json
{
  "run_id": "20261224-040547",
  "comments": [
    {
      "id": "c1",
      "shot_id": "home-iphone-18-pro-max-ax-xl",
      "x": 0.9,
      "y": 0.105,
      "rect": null,
      "tag": "polish",
      "note": "Check + button breathing room next to navigation title at AX-XL",
      "status": "open",
      "crop_path": ".mproof/20261224-040547/images/crops/c1-home-iphone-18-pro-max-ax-xl.png"
    }
  ]
}
```

*(Drag-rectangle comments populate `"rect": {"x", "y", "w", "h"}` with `"x": null, "y": null`, and `--crop` saves a padded patch with a red outline around the selected area.)*

<p align="left">
  <img src="docs/images/pin-crop.png" alt="Cropped pin patch with red crosshair" width="240" />
</p>

5. After fixing the UI, re-capture with `--baseline <run-id>` so you can verify the exact change with the before/after slider.

### 6. Publish to Cloudflare R2 (optional)

Uploads `index.html` and `images/*` in parallel via `cf r2 objects put` with explicit `Content-Type` headers (authenticate once with `cf auth login`):

```bash
# Pass flags directly
mproof publish 20261224-040547 \
  --bucket my-proofs \
  --public-url https://proofs.example.com \
  --prefix pipit

# Or set env vars once and pass --publish on capture
export MPROOF_R2_BUCKET=my-proofs
export MPROOF_R2_PUBLIC_URL=https://proofs.example.com
export MPROOF_R2_PREFIX=mproof
export MPROOF_UI_URL=https://proofs.example.com/ui/latest

# Publish the decoupled static UI bundle once (or whenever you iterate on the UI):
mproof publish-ui

# Every run HTML is now a ~1 KB stub referencing https://proofs.example.com/ui/latest/mproof.{css,js}:
mproof capture --scale standard --shot "home:--demo-seed" --publish
```

---

## Run Bundle Layout

Each run is self-contained under `.mproof/<run-id>/` (add `.mproof/` to your app repo's `.gitignore`):

```text
.mproof/20261224-040547/
├── index.html                           # ~1 KB UI stub (when MPROOF_UI_URL is set) or inline HTML fallback
└── images/
    ├── sheet.jpg                        # Stitched contact sheet (when 2+ shots)
    ├── home-iphone-18-pro-max-light.jpg
    ├── home-iphone-18-pro-max-dark.jpg
    ├── home-iphone-18-pro-max-ax-xl.jpg
    ├── diff-*.png                       # Generated only when --baseline detects changes
    └── crops/                           # Generated on demand by `mproof extract --feedback --crop`
```

Inside `index.html`, structured state lives in two JSON script tags:
- `<script type="application/json" id="mproof-manifest">`
- `<script type="application/json" id="mproof-feedback">`

`mproof extract` parses only the requested block with Python's stdlib `HTMLParser`—keeping agent context clean and token usage minimal.

---

## Command Reference

### `mproof capture` *(alias: `mproof run`)*

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--scale` | `quick` | `quick`, `standard`, `full`, or `auto` |
| `--shot "name:args"` | `home` | Repeatable screen label + launch arguments |
| `--current` | off | Capture what is currently on screen without relaunching |
| `--name` | `current` | Label for `--current` captures |
| `--devices` | from scale | `auto`, `all-booted`, or comma-separated UDIDs / name substrings |
| `--variants` | from scale | Comma-separated: `light`, `dark`, `ax-l`, `ax-xl`, `ax-xxl`, `dark-ax-xl` |
| `--bundle` | auto-detect | Override app bundle ID (auto-detected from `*.xcodeproj`) |
| `--app` | none | Optional `.app` bundle path to install before capturing |
| `--baseline` | none | Prior run ID, `index.html` path, or remote run URL for pixel diff & before/after slider |
| `--append` | none | Append new shots into an existing run ID or remote run URL |
| `--out-dir` | `.mproof` | Output root directory |
| `--wait-launch` | `1.0` | Initial seconds after launch before frame-settle check |
| `--wait-ui` | `0.9` | Seconds after live appearance / Dynamic Type change |
| `--keep-status-bar` | off | Skip `9:41` status bar override |
| `--lossless` | off | Save full-res PNGs instead of quality-88 JPEGs |
| `--ui-url` | `MPROOF_UI_URL` | Hosted UI base URL for ~1 KB thin HTML stubs (falls back to inline UI if unset) |
| `--inline-ui` | off | Force inline CSS/JS into `index.html` for offline single-file viewing |
| `--publish` | off | Upload the bundle to Cloudflare R2 immediately after capture (uses `--r2-bucket`/`--r2-url`/`--r2-prefix` or `MPROOF_R2_*` env vars) |

### `mproof extract <run-id|path/to/index.html|run-url>`

| Flag | Description |
| :--- | :--- |
| `--manifest` | Extract manifest JSON (default if no other flag is passed) |
| `--feedback` | Extract feedback comments from `#mproof-feedback` |
| `--crop` | With `--feedback`, save cropped crosshair patches in `images/crops/` |
| `--status open\|all` | Filter feedback comments (`open` by default) |
| `--shot <shot-id>` | Return metadata and local image path for one shot |
| `--sheet` | Return the contact sheet image path |

### `mproof publish <run-id|path>`

| Flag | Env Fallback | Description |
| :--- | :--- | :--- |
| `--bucket` | `MPROOF_R2_BUCKET` | Target Cloudflare R2 bucket name |
| `--public-url` | `MPROOF_R2_PUBLIC_URL` | Public base URL for the bucket |
| `--prefix` | `MPROOF_R2_PREFIX` | Optional object key prefix |

---

### `mproof publish-ui`

Uploads `src/mproof/ui/mproof.css` and `src/mproof/ui/mproof.js` to Cloudflare R2 (default prefix: `ui/latest`) and automatically purges those URLs from Cloudflare CDN cache via `cf cache purge`, so all thin run HTMLs pick up UI upgrades immediately.

| Flag | Env Fallback | Description |
| :--- | :--- | :--- |
| `--bucket` | `MPROOF_R2_BUCKET` | Target Cloudflare R2 bucket name |
| `--public-url` | `MPROOF_R2_PUBLIC_URL` | Public base URL for the bucket |
| `--prefix` | `ui/latest` | Object key prefix for UI assets |
| `--zone` | `MPROOF_CF_ZONE` | Cloudflare zone for cache purge (inferred from `--public-url` if omitted) |

---

## Using `mproof` with Coding Agents

A compact companion skill is included at [`skills/mproof/SKILL.md`](skills/mproof/SKILL.md). Point your agent setup at it (or copy it into your skills directory) so agents automatically:
1. Pick the cheapest `--scale` for each change.
2. Inspect only `sheet.jpg` / single shots—never `index.html`.
3. Use `mproof extract ... --feedback --crop` when addressing your review pins.

---

## Development

```bash
uv sync --extra dev
uv run pytest
```
