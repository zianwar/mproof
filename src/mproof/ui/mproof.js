(() => {
  const root = document.getElementById("mproof-root");
  if (!root) return;

  root.innerHTML = `
<header>
  <div class="title-wrap">
    <h1>mproof</h1>
    <span class="badge" id="run-id-badge"></span>
    <span class="badge accent" id="scale-badge"></span>
    <span class="badge" id="comment-count-badge">0 open comments</span>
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
<div class="toast" id="toast"></div>`;

  const manifestEl = document.getElementById("mproof-manifest");
  const feedbackEl = document.getElementById("mproof-feedback");
  const manifest = JSON.parse(manifestEl.textContent);
  const embeddedFeedback = JSON.parse(feedbackEl.textContent);
  const storageKey = "mproof-feedback:" + manifest.run_id;

  let feedback = embeddedFeedback;
  try {
    const saved = localStorage.getItem(storageKey);
    if (saved) {
      const parsed = JSON.parse(saved);
      const savedTs = Number(parsed.updated_at || 0);
      const embeddedTs = Number(embeddedFeedback.updated_at || 0);
      const useSaved = savedTs > 0
        ? savedTs >= embeddedTs
        : Array.isArray(parsed.comments) && parsed.comments.length >= (embeddedFeedback.comments || []).length;
      if (Array.isArray(parsed.comments) && useSaved) {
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
  const safeJson = (obj) => JSON.stringify(obj).replace(/<\//g, "<\\/");
  let toastTimer = null;
  const toast = (msg) => {
    const t = el("toast");
    t.textContent = msg;
    t.style.display = "block";
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (t.style.display = "none"), 1800);
  };

  function persist(touch = true) {
    feedback.run_id = manifest.run_id;
    if (touch) feedback.updated_at = Date.now();
    try { localStorage.setItem(storageKey, JSON.stringify(feedback)); } catch {}
    feedbackEl.textContent = JSON.stringify(feedback);
    const openCount = feedback.comments.filter((c) => c.status !== "resolved").length;
    el("comment-count-badge").textContent = `${openCount} open comment${openCount === 1 ? "" : "s"}`;
  }

  function nextId() {
    const nums = feedback.comments
      .map((c) => parseInt(String(c.id || "").replace(/^c/, ""), 10))
      .filter((n) => !Number.isNaN(n));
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
    feedback.comments.push({
      id: nextId(),
      shot_id: activeShot.id,
      x: pendingPin ? pendingPin.x : null,
      y: pendingPin ? pendingPin.y : null,
      rect: pendingRect ? { ...pendingRect } : null,
      tag: activeTag,
      note,
      status: "open",
    });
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

  function buildCleanHtml() {
    const cssLink = document.querySelector('link[data-mproof-ui="css"]');
    const jsTag = document.querySelector('script[data-mproof-ui="js"]');
    const styleEl = document.querySelector('style[data-mproof-ui="css"]');
    const headUi = cssLink
      ? `<link rel="stylesheet" data-mproof-ui="css" href="${cssLink.getAttribute("href")}" />`
      : styleEl
        ? `<style data-mproof-ui="css">${styleEl.textContent}</style>`
        : "";
    const bodyUi = jsTag && jsTag.getAttribute("src")
      ? `<script type="module" data-mproof-ui="js" src="${jsTag.getAttribute("src")}"></` + `script>`
      : jsTag
        ? `<script data-mproof-ui="js">${jsTag.textContent}</` + `script>`
        : "";
    return [
      "<!doctype html>",
      '<html lang="en">',
      "<head>",
      '<meta charset="utf-8" />',
      '<meta name="viewport" content="width=device-width,initial-scale=1" />',
      `<title>${document.title}</title>`,
      headUi,
      "</head>",
      "<body>",
      '<div id="mproof-root"></div>',
      `<script type="application/json" id="mproof-manifest">${safeJson(manifest)}</` + `script>`,
      `<script type="application/json" id="mproof-feedback">${safeJson(feedback)}</` + `script>`,
      bodyUi,
      "</body>",
      "</html>",
      "",
    ].join("\n");
  }

  el("btn-save").onclick = () => {
    persist();
    const html = buildCleanHtml();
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
  persist(false);
  renderFilters();
  renderGrid();
  const initialShot = new URLSearchParams(window.location.search).get("shot");
  if (initialShot) {
    const match = manifest.shots.find((s) => s.id === initialShot);
    if (match) openModal(match);
  }
})();
