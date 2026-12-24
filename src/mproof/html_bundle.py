"""Self-contained HTML review bundle renderer and stdlib section extractor."""

from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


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


_HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>mproof · __TITLE__</title>
<style>
  :root {
    --bg: #0f1115;
    --surface: #171a21;
    --surface-2: #1f242e;
    --border: #2a3140;
    --text: #eef1f6;
    --muted: #98a2b3;
    --accent: #10b981;
    --danger: #ef4444;
    --warn: #f59e0b;
    --info: #3b82f6;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", system-ui, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.4;
  }
  header {
    position: sticky; top: 0; z-index: 30;
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    padding: 12px 20px; background: rgba(15,17,21,0.92); backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border);
  }
  .title-wrap { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  h1 { font-size: 16px; margin: 0; font-weight: 600; }
  .badge {
    font-size: 11px; padding: 3px 8px; border-radius: 999px;
    background: var(--surface-2); color: var(--muted); border: 1px solid var(--border);
  }
  .badge.accent { color: #34d399; border-color: rgba(52,211,153,0.35); background: rgba(16,185,129,0.12); }
  .actions { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  button {
    cursor: pointer; border: 1px solid var(--border); background: var(--surface-2); color: var(--text);
    border-radius: 8px; padding: 7px 12px; font-size: 12px; font-weight: 500;
  }
  button:hover { border-color: #475569; }
  button.primary { background: var(--accent); border-color: var(--accent); color: #052e16; font-weight: 600; }
  .filters {
    display: flex; flex-wrap: wrap; gap: 8px; padding: 12px 20px; border-bottom: 1px solid var(--border);
    align-items: center;
  }
  .chip {
    padding: 5px 10px; border-radius: 999px; font-size: 12px;
    background: var(--surface); border: 1px solid var(--border); color: var(--muted);
  }
  .chip.active { background: var(--text); color: #0f1115; border-color: var(--text); font-weight: 600; }
  .grid {
    display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px; padding: 20px; max-width: 1600px; margin: 0 auto;
  }
  .card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 12px; overflow: hidden;
    display: flex; flex-direction: column;
  }
  .card-head {
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
    padding: 10px 12px; border-bottom: 1px solid var(--border); font-size: 12px;
  }
  .card-title { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .card-meta { color: var(--muted); font-size: 11px; }
  .img-wrap {
    position: relative; background: #000; cursor: zoom-in; aspect-ratio: 9 / 19.5; overflow: hidden;
  }
  .img-wrap img { width: 100%; height: 100%; object-fit: contain; display: block; }
  .pin {
    position: absolute; transform: translate(-50%, -50%);
    width: 22px; height: 22px; border-radius: 50%;
    background: var(--danger); color: #fff; font-size: 11px; font-weight: 700;
    display: flex; align-items: center; justify-content: center;
    border: 2px solid #fff; box-shadow: 0 2px 6px rgba(0,0,0,0.45); pointer-events: none;
  }
  .pin.tag-polish { background: var(--info); }
  .pin.resolved { opacity: 0.45; }
  .rect-box {
    position: absolute; border: 2px solid var(--danger);
    background: rgba(239,68,68,0.14); border-radius: 4px; pointer-events: none;
  }
  .rect-box.tag-polish { border-color: var(--info); background: rgba(59,130,246,0.14); }
  .rect-box.pending { border-style: dashed; border-color: #fff; background: rgba(255,255,255,0.14); }
  .rect-box.resolved { opacity: 0.4; }
  .rect-badge {
    position: absolute; top: -10px; left: -10px;
    width: 20px; height: 20px; border-radius: 50%;
    background: var(--danger); color: #fff; font-size: 10px; font-weight: 700;
    display: flex; align-items: center; justify-content: center;
    border: 2px solid #fff; box-shadow: 0 2px 6px rgba(0,0,0,0.45);
  }
  .rect-box.tag-polish .rect-badge { background: var(--info); }
  .tag-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .tag-btn {
    display: flex; align-items: center; justify-content: center; gap: 6px;
    padding: 7px 10px; font-size: 12px; font-weight: 600;
    background: var(--bg); color: var(--muted); border: 1px solid var(--border); border-radius: 8px;
  }
  .tag-btn.active[data-tag="fix"] { background: rgba(239,68,68,0.16); color: #fca5a5; border-color: var(--danger); }
  .tag-btn.active[data-tag="polish"] { background: rgba(59,130,246,0.16); color: #93c5fd; border-color: var(--info); }
  .card-foot { padding: 8px 12px; display: flex; justify-content: space-between; align-items: center; font-size: 11px; color: var(--muted); }
  .diff-pill { color: #fca5a5; font-weight: 600; }
  .modal {
    position: fixed; inset: 0; z-index: 60; background: rgba(0,0,0,0.85);
    display: none; grid-template-columns: minmax(0, 1fr) 360px; gap: 0;
  }
  .modal.open { display: grid; }
  .stage {
    position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: 20px; overflow: auto;
  }
  .stage-toolbar { display: flex; gap: 8px; margin-bottom: 10px; align-items: center; flex-wrap: wrap; }
  .canvas-box { position: relative; display: inline-block; max-height: 82vh; user-select: none; }
  .canvas-box img { max-height: 82vh; max-width: 100%; display: block; border-radius: 8px; }
  .canvas-box.pin-mode { cursor: crosshair; }
  .compare-overlay { position: absolute; inset: 0; overflow: hidden; border-radius: 8px; pointer-events: none; }
  .compare-overlay img { max-height: 82vh; max-width: none; height: 100%; width: 100%; object-fit: contain; }
  .compare-line { position: absolute; top: 0; bottom: 0; width: 2px; background: #fff; box-shadow: 0 0 6px #000; pointer-events: none; }
  .sidebar {
    background: var(--surface); border-left: 1px solid var(--border);
    display: flex; flex-direction: column; padding: 16px; gap: 12px; overflow-y: auto;
  }
  .sidebar h2 { font-size: 14px; margin: 0; }
  .comment-form { display: flex; flex-direction: column; gap: 8px; padding: 10px; background: var(--surface-2); border-radius: 8px; border: 1px solid var(--border); }
  textarea, select {
    width: 100%; background: var(--bg); color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 8px; font-family: inherit; font-size: 12px;
  }
  .comment-list { display: flex; flex-direction: column; gap: 8px; }
  .comment-item {
    background: var(--surface-2); border: 1px solid var(--border); border-radius: 8px; padding: 9px 10px; font-size: 12px;
  }
  .comment-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; font-size: 11px; color: var(--muted); }
  .toast {
    position: fixed; bottom: 18px; left: 50%; transform: translateX(-50%);
    background: #10b981; color: #052e16; font-weight: 600; font-size: 12px;
    padding: 8px 14px; border-radius: 999px; display: none; z-index: 90;
  }
  @media (max-width: 860px) { .modal.open { grid-template-columns: 1fr; } .sidebar { max-height: 45vh; border-left: none; border-top: 1px solid var(--border); } }
</style>
</head>
<body>
<header>
  <div class="title-wrap">
    <h1>mproof</h1>
    <span class="badge" id="run-id-badge"></span>
    <span class="badge accent" id="scale-badge"></span>
    <span class="badge" id="comment-count-badge">0 comments</span>
  </div>
  <div class="actions">
    <button id="btn-copy">Copy Feedback JSON</button>
    <button class="primary" id="btn-save">Save HTML</button>
  </div>
</header>
<div class="filters" id="filters"></div>
<main class="grid" id="grid"></main>

<div class="modal" id="modal">
  <div class="stage">
    <div class="stage-toolbar">
      <strong id="modal-title" style="font-size:13px"></strong>
      <button id="btn-view-current">Current</button>
      <button id="btn-view-compare" style="display:none">Before / After</button>
      <button id="btn-view-diff" style="display:none">Diff Overlay</button>
      <input type="range" id="compare-slider" min="0" max="100" value="50" style="display:none;width:140px" />
      <button id="btn-close">Close (Esc)</button>
    </div>
    <div class="canvas-box pin-mode" id="canvas-box">
      <img id="modal-img" alt="" />
      <div class="compare-overlay" id="compare-overlay" style="display:none">
        <img id="compare-img" alt="" />
      </div>
      <div class="compare-line" id="compare-line" style="display:none"></div>
      <div id="modal-pins"></div>
    </div>
    <div style="font-size:11px;color:var(--muted);margin-top:8px">Click to pin, or press and drag to select an area. Esc clears selection, then closes.</div>
  </div>
  <aside class="sidebar">
    <h2>Feedback</h2>
    <div class="comment-form">
      <div style="font-size:11px;color:var(--muted)" id="pin-coord-label">Shot-level note (click to pin or drag area)</div>
      <div class="tag-row" id="tag-row">
        <button type="button" class="tag-btn active" data-tag="fix">🐛 Fix</button>
        <button type="button" class="tag-btn" data-tag="polish">✨ Polish</button>
      </div>
      <textarea id="comment-note" rows="3" placeholder="Describe what to adjust..."></textarea>
      <button class="primary" id="btn-add-comment">Add Comment</button>
    </div>
    <div class="comment-list" id="comment-list"></div>
  </aside>
</div>
<div class="toast" id="toast"></div>

<script type="application/json" id="mproof-manifest">__MANIFEST_JSON__</script>
<script type="application/json" id="mproof-feedback">__FEEDBACK_JSON__</script>
<script>
(() => {
  const manifest = JSON.parse(document.getElementById("mproof-manifest").textContent);
  const embeddedFeedback = JSON.parse(document.getElementById("mproof-feedback").textContent);
  const storageKey = "mproof-feedback:" + manifest.run_id;

  let feedback = embeddedFeedback;
  try {
    const saved = localStorage.getItem(storageKey);
    if (saved) {
      const parsed = JSON.parse(saved);
      if (Array.isArray(parsed.comments) && parsed.comments.length >= (embeddedFeedback.comments || []).length) {
        feedback = parsed;
      }
    }
  } catch {}
  if (!Array.isArray(feedback.comments)) feedback.comments = [];

  const TAG_EMOJI = { fix: "🐛", polish: "✨" };
  let activeFilter = "all";
  let activeShot = null;
  let activeTag = "fix";
  let pendingPin = null;
  let pendingRect = null;
  let dragStart = null;
  let viewMode = "current";

  const el = (id) => document.getElementById(id);
  const toast = (msg) => {
    const t = el("toast");
    t.textContent = msg;
    t.style.display = "block";
    setTimeout(() => (t.style.display = "none"), 1800);
  };

  function persist() {
    feedback.run_id = manifest.run_id;
    try { localStorage.setItem(storageKey, JSON.stringify(feedback)); } catch {}
    el("mproof-feedback").textContent = JSON.stringify(feedback);
    const openCount = feedback.comments.filter((c) => c.status !== "resolved").length;
    el("comment-count-badge").textContent = `${openCount} open comment${openCount === 1 ? "" : "s"}`;
  }

  function nextId() {
    const nums = feedback.comments.map((c) => parseInt(String(c.id || "").replace(/^c/, ""), 10)).filter((n) => !Number.isNaN(n));
    return "c" + ((nums.length ? Math.max(...nums) : 0) + 1);
  }

  function renderFilters() {
    const box = el("filters");
    box.innerHTML = "";
    const names = [...new Set(manifest.shots.map((s) => s.name))];
    const variants = [...new Set(manifest.shots.map((s) => s.variant))];
    const devices = [...new Set(manifest.shots.map((s) => s.device))];
    const chips = [
      { key: "all", label: `All (${manifest.shots.length})` },
      ...names.map((n) => ({ key: "name:" + n, label: n })),
      ...variants.map((v) => ({ key: "var:" + v, label: v })),
      ...devices.map((d) => ({ key: "dev:" + d, label: d })),
    ];
    for (const c of chips) {
      const b = document.createElement("button");
      b.className = "chip" + (activeFilter === c.key ? " active" : "");
      b.textContent = c.label;
      b.onclick = () => { activeFilter = c.key; renderFilters(); renderGrid(); };
      box.appendChild(b);
    }
  }

  function filteredShots() {
    if (activeFilter === "all") return manifest.shots;
    if (activeFilter.startsWith("name:")) return manifest.shots.filter((s) => s.name === activeFilter.slice(5));
    if (activeFilter.startsWith("var:")) return manifest.shots.filter((s) => s.variant === activeFilter.slice(4));
    if (activeFilter.startsWith("dev:")) return manifest.shots.filter((s) => s.device === activeFilter.slice(4));
    return manifest.shots;
  }

  function renderGrid() {
    const grid = el("grid");
    grid.innerHTML = "";
    for (const shot of filteredShots()) {
      const card = document.createElement("article");
      card.className = "card";
      const shotComments = feedback.comments.filter((c) => c.shot_id === shot.id);
      const pinsHtml = shotComments
        .map((c) => {
          const num = String(c.id).replace(/^c/, "");
          const res = c.status === "resolved" ? "resolved" : "";
          if (c.rect) {
            const r = c.rect;
            return `<div class="rect-box tag-${c.tag} ${res}" style="left:${(r.x * 100).toFixed(2)}%;top:${(r.y * 100).toFixed(2)}%;width:${(r.w * 100).toFixed(2)}%;height:${(r.h * 100).toFixed(2)}%"><div class="rect-badge">${num}</div></div>`;
          }
          if (c.x !== null && c.y !== null && c.x !== undefined && c.y !== undefined) {
            return `<div class="pin tag-${c.tag} ${res}" style="left:${(c.x * 100).toFixed(2)}%;top:${(c.y * 100).toFixed(2)}%">${num}</div>`;
          }
          return "";
        })
        .join("");
      const diffBadge = typeof shot.diff_pct === "number" && shot.diff_pct > 0
        ? `<span class="diff-pill">${shot.diff_pct}% diff</span>` : "";
      card.innerHTML = `
        <div class="card-head">
          <div>
            <div class="card-title">${shot.name} · ${shot.variant}</div>
            <div class="card-meta">${shot.device} · ${shot.width}×${shot.height}</div>
          </div>
          ${diffBadge}
        </div>
        <div class="img-wrap"><img loading="lazy" src="${shot.image}" alt="${shot.id}" />${pinsHtml}</div>
        <div class="card-foot">
          <span>${shotComments.length} note${shotComments.length === 1 ? "" : "s"}</span>
          <span>${Math.round((shot.bytes || 0) / 1024)} KB</span>
        </div>`;
      card.querySelector(".img-wrap").onclick = () => openModal(shot);
      grid.appendChild(card);
    }
  }

  function updateModalView() {
    if (!activeShot) return;
    const overlay = el("compare-overlay");
    const line = el("compare-line");
    const slider = el("compare-slider");
    if (viewMode === "diff" && activeShot.diff_image) {
      el("modal-img").src = activeShot.diff_image;
      overlay.style.display = "none"; line.style.display = "none"; slider.style.display = "none";
    } else if (viewMode === "compare" && activeShot.baseline_image) {
      el("modal-img").src = activeShot.image;
      el("compare-img").src = activeShot.baseline_image;
      const pct = slider.value;
      overlay.style.display = "block";
      overlay.style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
      line.style.display = "block";
      line.style.left = pct + "%";
      slider.style.display = "inline-block";
    } else {
      el("modal-img").src = activeShot.image;
      overlay.style.display = "none"; line.style.display = "none"; slider.style.display = "none";
    }
    renderModalPins();
  }

  function renderModalPins() {
    const box = el("modal-pins");
    box.innerHTML = "";
    if (!activeShot) return;
    const list = feedback.comments.filter((c) => c.shot_id === activeShot.id);
    for (const c of list) {
      const num = String(c.id).replace(/^c/, "");
      const res = c.status === "resolved" ? "resolved" : "";
      if (c.rect) {
        const r = c.rect;
        const d = document.createElement("div");
        d.className = `rect-box tag-${c.tag} ${res}`;
        d.style.left = (r.x * 100).toFixed(2) + "%";
        d.style.top = (r.y * 100).toFixed(2) + "%";
        d.style.width = (r.w * 100).toFixed(2) + "%";
        d.style.height = (r.h * 100).toFixed(2) + "%";
        d.innerHTML = `<div class="rect-badge">${num}</div>`;
        box.appendChild(d);
      } else if (c.x !== null && c.y !== null && c.x !== undefined && c.y !== undefined) {
        const p = document.createElement("div");
        p.className = `pin tag-${c.tag} ${res}`;
        p.style.left = (c.x * 100).toFixed(2) + "%";
        p.style.top = (c.y * 100).toFixed(2) + "%";
        p.textContent = num;
        box.appendChild(p);
      }
    }
    if (pendingRect) {
      const d = document.createElement("div");
      d.className = "rect-box pending";
      d.style.left = (pendingRect.x * 100).toFixed(2) + "%";
      d.style.top = (pendingRect.y * 100).toFixed(2) + "%";
      d.style.width = (pendingRect.w * 100).toFixed(2) + "%";
      d.style.height = (pendingRect.h * 100).toFixed(2) + "%";
      box.appendChild(d);
    } else if (pendingPin) {
      const p = document.createElement("div");
      p.className = "pin";
      p.style.background = "#ffffff";
      p.style.color = "#111";
      p.style.left = (pendingPin.x * 100).toFixed(2) + "%";
      p.style.top = (pendingPin.y * 100).toFixed(2) + "%";
      p.textContent = "+";
      box.appendChild(p);
    }
  }

  function clearPendingSelection() {
    pendingPin = null;
    pendingRect = null;
    dragStart = null;
    el("pin-coord-label").textContent = "Shot-level note (click to pin or drag area)";
    renderModalPins();
  }

  function renderComments() {
    const list = el("comment-list");
    list.innerHTML = "";
    if (!activeShot) return;
    const items = feedback.comments.filter((c) => c.shot_id === activeShot.id);
    if (!items.length) {
      list.innerHTML = '<div style="font-size:12px;color:var(--muted)">No comments yet on this shot.</div>';
      return;
    }
    for (const c of items) {
      const div = document.createElement("div");
      div.className = "comment-item";
      const emoji = TAG_EMOJI[c.tag] || "🐛";
      const loc = c.rect
        ? `area ${(c.rect.w * 100).toFixed(0)}%×${(c.rect.h * 100).toFixed(0)}%`
        : (c.x !== null && c.y !== null && c.x !== undefined && c.y !== undefined)
          ? `(${c.x.toFixed(2)}, ${c.y.toFixed(2)})`
          : "shot";
      div.innerHTML = `
        <div class="comment-head">
          <span><strong>#${c.id}</strong> ${emoji} · ${loc}</span>
          <span>
            <button data-act="toggle">${c.status === "resolved" ? "Reopen" : "Resolve"}</button>
            <button data-act="del">×</button>
          </span>
        </div>
        <div></div>`;
      div.querySelector("div:last-child").textContent = c.note;
      div.querySelector('[data-act="toggle"]').onclick = () => {
        c.status = c.status === "resolved" ? "open" : "resolved";
        persist(); renderComments(); renderModalPins(); renderGrid();
      };
      div.querySelector('[data-act="del"]').onclick = () => {
        feedback.comments = feedback.comments.filter((x) => x.id !== c.id);
        persist(); renderComments(); renderModalPins(); renderGrid();
      };
      list.appendChild(div);
    }
  }

  function openModal(shot) {
    activeShot = shot;
    clearPendingSelection();
    viewMode = "current";
    el("modal-title").textContent = `${shot.name} · ${shot.device} · ${shot.variant}`;
    el("btn-view-compare").style.display = shot.baseline_image ? "inline-block" : "none";
    el("btn-view-diff").style.display = shot.diff_image ? "inline-block" : "none";
    el("modal").classList.add("open");
    updateModalView();
    renderComments();
  }

  function closeModal() {
    el("modal").classList.remove("open");
    activeShot = null;
    clearPendingSelection();
  }

  el("btn-close").onclick = closeModal;
  el("btn-view-current").onclick = () => { viewMode = "current"; updateModalView(); };
  el("btn-view-compare").onclick = () => { viewMode = "compare"; updateModalView(); };
  el("btn-view-diff").onclick = () => { viewMode = "diff"; updateModalView(); };
  el("compare-slider").oninput = updateModalView;

  for (const btn of document.querySelectorAll("#tag-row .tag-btn")) {
    btn.onclick = () => {
      activeTag = btn.dataset.tag;
      for (const b of document.querySelectorAll("#tag-row .tag-btn")) {
        b.classList.toggle("active", b === btn);
      }
    };
  }

  function normPoint(e) {
    const img = el("modal-img");
    const rect = img.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    return {
      x: Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)),
      y: Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height)),
      px: e.clientX,
      py: e.clientY,
    };
  }

  const canvasBox = el("canvas-box");
  canvasBox.onpointerdown = (e) => {
    if (e.button !== 0) return;
    const pt = normPoint(e);
    if (!pt) return;
    e.preventDefault();
    canvasBox.setPointerCapture(e.pointerId);
    dragStart = pt;
    pendingPin = null;
    pendingRect = null;
  };

  canvasBox.onpointermove = (e) => {
    if (!dragStart) return;
    const pt = normPoint(e);
    if (!pt) return;
    const dx = Math.abs(pt.px - dragStart.px);
    const dy = Math.abs(pt.py - dragStart.py);
    if (dx >= 6 || dy >= 6) {
      const x = Math.min(dragStart.x, pt.x);
      const y = Math.min(dragStart.y, pt.y);
      const w = Math.abs(pt.x - dragStart.x);
      const h = Math.abs(pt.y - dragStart.y);
      pendingRect = {
        x: Number(x.toFixed(4)),
        y: Number(y.toFixed(4)),
        w: Number(w.toFixed(4)),
        h: Number(h.toFixed(4)),
      };
      pendingPin = null;
      el("pin-coord-label").textContent = `Selected area (${(w * 100).toFixed(0)}% × ${(h * 100).toFixed(0)}%)`;
      renderModalPins();
    }
  };

  canvasBox.onpointerup = (e) => {
    if (!dragStart) return;
    const pt = normPoint(e) || dragStart;
    const dx = Math.abs(pt.px - dragStart.px);
    const dy = Math.abs(pt.py - dragStart.py);
    if (dx < 6 && dy < 6) {
      pendingPin = { x: Number(pt.x.toFixed(4)), y: Number(pt.y.toFixed(4)) };
      pendingRect = null;
      el("pin-coord-label").textContent = `Pinned at (${pendingPin.x.toFixed(2)}, ${pendingPin.y.toFixed(2)})`;
      renderModalPins();
    }
    dragStart = null;
    el("comment-note").focus();
  };

  el("btn-add-comment").onclick = () => {
    if (!activeShot) return;
    const note = el("comment-note").value.trim();
    if (!note) return;
    const entry = {
      id: nextId(),
      shot_id: activeShot.id,
      x: pendingPin ? pendingPin.x : null,
      y: pendingPin ? pendingPin.y : null,
      rect: pendingRect ? { ...pendingRect } : null,
      tag: activeTag,
      note,
      status: "open",
    };
    feedback.comments.push(entry);
    el("comment-note").value = "";
    clearPendingSelection();
    persist(); renderComments(); renderModalPins(); renderGrid();
  };

  el("btn-copy").onclick = async () => {
    persist();
    try {
      await navigator.clipboard.writeText(JSON.stringify(feedback, null, 2));
      toast("Feedback JSON copied");
    } catch {
      toast("Copy failed — use Save HTML");
    }
  };

  el("btn-save").onclick = () => {
    persist();
    const html = "<!doctype html>\\n" + document.documentElement.outerHTML;
    const blob = new Blob([html], { type: "text/html;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "index.html";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    toast("Saved index.html with embedded feedback");
  };

  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !activeShot) return;
    if (pendingPin || pendingRect) {
      clearPendingSelection();
    } else {
      closeModal();
    }
  });

  el("run-id-badge").textContent = manifest.run_id;
  el("scale-badge").textContent = `scale: ${manifest.scale}`;
  persist();
  renderFilters();
  renderGrid();
  const initialShot = new URLSearchParams(window.location.search).get("shot");
  if (initialShot) {
    const match = manifest.shots.find((s) => s.id === initialShot);
    if (match) openModal(match);
  }
})();
</script>
</body>
</html>
"""


def write_html_bundle(
    run_dir: Path,
    manifest: dict[str, Any],
    feedback: dict[str, Any] | None = None,
) -> Path:
    fb = feedback if feedback is not None else {"run_id": manifest["run_id"], "comments": []}
    html = (
        _HTML_TEMPLATE.replace("__TITLE__", str(manifest["run_id"]))
        .replace("__MANIFEST_JSON__", _safe_json_for_script(manifest))
        .replace("__FEEDBACK_JSON__", _safe_json_for_script(fb))
    )
    out = run_dir / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
