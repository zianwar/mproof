"""HTML review bundle renderer (hosted UI stub or inline fallback) and section extractor."""

from __future__ import annotations

import base64
import json
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

UI_DIR = Path(__file__).parent / "ui"
DEVICES_DIR = UI_DIR / "devices"


def _safe_json_for_script(data: Any) -> str:
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("</", "<\\/")


class _ScriptJSONExtractor(HTMLParser):
    def __init__(self, target_id: str) -> None:
        super().__init__(convert_charrefs=False)
        self.target_id = target_id
        self._in_target = False
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "script":
            return
        attr_map = {k.lower(): v for k, v in attrs}
        if attr_map.get("id") == self.target_id:
            self._in_target = True
            self._chunks = []

    def handle_data(self, data: str) -> None:
        if self._in_target:
            self._chunks.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._in_target and tag.lower() == "script":
            self._in_target = False

    def result(self) -> str:
        return "".join(self._chunks).strip()


def extract_section(html_path: Path, section_id: str) -> dict[str, Any]:
    text = html_path.read_text(encoding="utf-8")
    parser = _ScriptJSONExtractor(section_id)
    parser.feed(text)
    raw = parser.result()
    if not raw:
        raise ValueError(f"Section '{section_id}' not found in {html_path}")
    return json.loads(raw)


def ui_asset_paths() -> list[Path]:
    assets = [UI_DIR / "mproof.css", UI_DIR / "mproof.js"]
    if DEVICES_DIR.is_dir():
        assets.extend(sorted(p for p in DEVICES_DIR.glob("*.png") if p.is_file()))
    return assets


def _inline_device_icons_script() -> str:
    if not DEVICES_DIR.is_dir():
        return ""
    icons: dict[str, str] = {}
    for p in sorted(DEVICES_DIR.glob("*.png")):
        if not p.is_file():
            continue
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        icons[p.name] = f"data:image/png;base64,{b64}"
    if not icons:
        return ""
    return f"window.__MPROOF_DEVICE_ICONS__={_safe_json_for_script(icons)};\n"


def write_html_bundle(
    run_dir: Path,
    manifest: dict[str, Any],
    feedback: dict[str, Any] | None = None,
    ui_url: str | None = None,
) -> Path:
    manifest_with_ver = {"schema_version": 1, **manifest}
    fb = feedback if feedback is not None else {"run_id": manifest["run_id"], "comments": []}

    if ui_url:
        base = ui_url.rstrip("/")
        head_ui = f'<link rel="stylesheet" data-mproof-ui="css" href="{base}/mproof.css" />'
        body_ui = f'<script type="module" data-mproof-ui="js" src="{base}/mproof.js"></script>'
    else:
        css = (UI_DIR / "mproof.css").read_text(encoding="utf-8")
        js = (UI_DIR / "mproof.js").read_text(encoding="utf-8")
        head_ui = f'<style data-mproof-ui="css">\n{css}\n</style>'
        body_ui = f'<script data-mproof-ui="js">\n{_inline_device_icons_script()}{js}\n</script>'

    html = "\n".join(
        [
            "<!doctype html>",
            '<html lang="en">',
            "<head>",
            '<meta charset="utf-8" />',
            '<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,viewport-fit=cover" />',
            f"<title>mproof · {manifest['run_id']}</title>",
            head_ui,
            "</head>",
            "<body>",
            '<div id="mproof-root"></div>',
            f'<script type="application/json" id="mproof-manifest">{_safe_json_for_script(manifest_with_ver)}</script>',
            f'<script type="application/json" id="mproof-feedback">{_safe_json_for_script(fb)}</script>',
            body_ui,
            "</body>",
            "</html>",
            "",
        ]
    )
    out = run_dir / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
