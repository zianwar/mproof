(() => {
  const root = document.getElementById("mproof-root");
  if (!root) return;

  root.innerHTML = `
<header>
  <div class="title-wrap">
    <h1>mproof</h1>
    <span class="badge" id="run-id-badge"></span>
    <span class="badge accent" id="scale-badge"></span>
    <button type="button" class="badge clickable" id="comment-count-badge">0 open comments</button>
  </div>
  <div class="actions">
    <button type="button" class="theme-btn" id="btn-theme" title="Toggle light/dark mode" aria-label="Toggle theme"></button>
    <button type="button" id="btn-copy">Copy JSON</button>
    <button type="button" id="btn-save">Save HTML</button>
    <button type="button" class="primary" id="btn-copy-prompt">Copy Agent Prompt</button>
  </div>
</header>
<div class="workspace">
  <aside class="device-sidebar" id="device-sidebar">
    <div class="device-sidebar-head">
      <span class="device-sidebar-label">Devices</span>
      <span class="badge" id="device-count-badge">0</span>
    </div>
    <div class="device-list" id="device-list"></div>
  </aside>
  <div class="main-pane">
    <div class="filters" id="filters"></div>
    <main class="gallery" id="gallery"></main>
  </div>
</div>

<div class="modal" id="modal">
  <button type="button" class="modal-close-btn" id="btn-close" title="Close (Esc)" aria-label="Close modal">×</button>
  <div class="stage">
    <div class="stage-toolbar">
      <div class="toolbar-left">
        <button type="button" id="btn-prev" title="Previous screen (←)">←</button>
        <span class="nav-counter" id="nav-counter"></span>
        <button type="button" id="btn-next" title="Next screen (→)">→</button>
        <select id="modal-screen-switch" class="screen-select" style="display:none" aria-label="Switch screen"></select>
        <strong id="modal-title" style="font-size:13px;margin-left:4px"></strong>
        <span class="modal-device-pill" id="modal-device-pill"></span>
      </div>
      <div class="toolbar-right">
        <div class="seg-group" id="modal-variant-switch" style="display:none"></div>
        <div class="seg-group" id="modal-compare-switch" style="display:none">
          <button type="button" class="seg-btn active" data-mode="current">Current</button>
          <button type="button" class="seg-btn" data-mode="compare" id="btn-view-compare">Slider</button>
          <button type="button" class="seg-btn" data-mode="sbs" id="btn-view-sbs">Side-by-Side</button>
          <button type="button" class="seg-btn" data-mode="diff" id="btn-view-diff">Diff</button>
        </div>
        <input type="range" id="compare-slider" min="0" max="100" value="50" style="display:none;width:120px" />
      </div>
    </div>
    <div class="stage-body">
      <div class="canvas-box pin-mode" id="canvas-box">
        <img id="modal-img" alt="" />
        <div class="compare-overlay" id="compare-overlay" style="display:none">
          <img id="compare-img" alt="" />
        </div>
        <div class="compare-line" id="compare-line" style="display:none"></div>
        <div class="compare-tag left" id="compare-tag-left">Before</div>
        <div class="compare-tag right" id="compare-tag-right">After</div>
        <div id="modal-pins"></div>
      </div>
      <div class="side-by-side" id="sbs-box">
        <div class="sbs-col"><span class="sbs-label">Before</span><img id="sbs-before" alt="" /></div>
        <div class="sbs-col"><span class="sbs-label">After</span><img id="sbs-after" alt="" /></div>
      </div>
    </div>
    <div class="stage-hint">Click to pin or drag to select an area · ← → switch screens on this device · 1–9 switch variant · ⌘↵ add · Esc clear / close</div>
  </div>
  <aside class="sidebar">
    <div class="sidebar-head">
      <h2>Feedback</h2>
      <div class="seg-group" id="sidebar-scope">
        <button type="button" class="seg-btn active" data-scope="shot">This shot</button>
        <button type="button" class="seg-btn" data-scope="all">All open</button>
      </div>
    </div>
    <div class="comment-form">
      <div style="font-size:11px;color:var(--muted)" id="pin-coord-label">Shot-level note (click to pin or drag area)</div>
      <div class="tag-row" id="tag-row">
        <button type="button" class="tag-btn active" data-tag="fix">🐛 Fix</button>
        <button type="button" class="tag-btn" data-tag="polish">✨ Polish</button>
      </div>
      <textarea id="comment-note" rows="3" placeholder="Describe what to adjust... (⌘↵ to add)"></textarea>
      <button type="button" class="primary" id="btn-add-comment">Add Comment</button>
    </div>
    <div class="comment-list" id="comment-list"></div>
    <div class="sidebar-footer" id="sidebar-footer">
      <button type="button" class="primary" id="btn-modal-copy-prompt">Copy Agent Prompt</button>
    </div>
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
  const devicesOrder = [...new Set(manifest.shots.map((s) => s.device))];
  let activeDevice = devicesOrder[0] || null;
  const filters = { screen: "all", variant: "all", commentedOnly: false, changedOnly: false };
  let activeShot = null;
  let activeTag = "fix";
  let pendingPin = null;
  let pendingRect = null;
  let dragStart = null;
  let viewMode = "current";
  let sidebarScope = "shot";
  let highlightedCommentId = null;

  const el = (id) => document.getElementById(id);
  const safeJson = (obj) => JSON.stringify(obj).replace(/<\//g, "<\\/");
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));

  const THEME_KEY = "mproof-theme";
  function applyTheme(theme) {
    const resolved = theme === "light" ? "light" : "dark";
    document.documentElement.dataset.theme = resolved;
    const btn = el("btn-theme");
    if (btn) {
      btn.textContent = resolved === "light" ? "🌙 Dark" : "☀️ Light";
      btn.title = resolved === "light" ? "Switch to Dark Mode" : "Switch to Light Mode";
    }
  }
  function initTheme() {
    let saved = null;
    try { saved = localStorage.getItem(THEME_KEY); } catch {}
    if (saved === "light" || saved === "dark") {
      applyTheme(saved);
    } else {
      const prefersLight = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches;
      applyTheme(prefersLight ? "light" : "dark");
    }
  }
  initTheme();
  el("btn-theme").onclick = () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    try { localStorage.setItem(THEME_KEY, next); } catch {}
    applyTheme(next);
  };

  const uiJsTag = document.querySelector('script[data-mproof-ui="js"]');
  const uiBaseUrl = uiJsTag && uiJsTag.src ? uiJsTag.src : null;

  function deviceIconFilename(deviceName) {
    const low = String(deviceName || "").toLowerCase();
    if (low.includes("ipad")) return "ipad.png";
    if (low.includes("duo") || low.includes("fold")) return "iphone-duo.png";
    if (low.includes("pro max")) return "iphone-pro-max.png";
    if (low.includes("pro")) return "iphone-pro.png";
    if (low.includes("air")) return "iphone-air.png";
    if (/\bse\b/.test(low)) return "iphone-se.png";
    if (/\d+e\b/.test(low) || low.includes("mini")) return "iphone-e.png";
    return "iphone-standard.png";
  }

  function deviceIconSrc(deviceName) {
    const file = deviceIconFilename(deviceName);
    const inlineIcons = window.__MPROOF_DEVICE_ICONS__;
    if (inlineIcons && inlineIcons[file]) return inlineIcons[file];
    if (uiBaseUrl) {
      try {
        return new URL("devices/" + file, uiBaseUrl).href;
      } catch {}
    }
    return "";
  }

  let toastTimer = null;
  const toast = (msg) => {
    const t = el("toast");
    t.textContent = msg;
    t.style.display = "block";
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (t.style.display = "none"), 2000);
  };

  function variantPillClass(v) {
    if (v === "light") return "v-light";
    if (v === "dark") return "v-dark";
    if (String(v).includes("ax")) return "v-ax";
    return "";
  }

  function openComments() {
    return feedback.comments.filter((c) => c.status !== "resolved");
  }

  function updateSidebarFooter() {
    const openCount = openComments().length;
    const footer = el("sidebar-footer");
    const btn = el("btn-modal-copy-prompt");
    footer.classList.toggle("visible", openCount > 0);
    btn.textContent = `Copy Agent Prompt (${openCount} open)`;
  }

  function persist(touch = true) {
    feedback.run_id = manifest.run_id;
    if (touch) feedback.updated_at = Date.now();
    try { localStorage.setItem(storageKey, JSON.stringify(feedback)); } catch {}
    feedbackEl.textContent = JSON.stringify(feedback);
    const openCount = openComments().length;
    const badge = el("comment-count-badge");
    badge.textContent = `${openCount} open comment${openCount === 1 ? "" : "s"}`;
    badge.classList.toggle("has-open", openCount > 0);
    updateSidebarFooter();
  }

  function nextId() {
    const nums = feedback.comments
      .map((c) => parseInt(String(c.id || "").replace(/^c/, ""), 10))
      .filter((n) => !Number.isNaN(n));
    return "c" + ((nums.length ? Math.max(...nums) : 0) + 1);
  }

  function shotsForDevice(device) {
    return manifest.shots.filter((s) => s.device === device);
  }

  function filteredShots() {
    const commentedIds = new Set(openComments().map((c) => c.shot_id));
    return shotsForDevice(activeDevice).filter((s) => {
      if (filters.screen !== "all" && s.name !== filters.screen) return false;
      if (filters.variant !== "all" && s.variant !== filters.variant) return false;
      if (filters.commentedOnly && !commentedIds.has(s.id)) return false;
      if (filters.changedOnly && !(typeof s.diff_pct === "number" && s.diff_pct > 0.05)) return false;
      return true;
    });
  }

  function isFiltered() {
    return filters.screen !== "all" || filters.variant !== "all"
      || filters.commentedOnly || filters.changedOnly;
  }

  function selectDevice(device) {
    if (!device || device === activeDevice) return;
    activeDevice = device;
    const devShots = shotsForDevice(activeDevice);
    if (filters.screen !== "all" && !devShots.some((s) => s.name === filters.screen)) {
      filters.screen = "all";
    }
    if (filters.variant !== "all" && !devShots.some((s) => s.variant === filters.variant)) {
      filters.variant = "all";
    }
    renderDeviceSidebar();
    renderFilters();
    renderGallery();
  }

  function renderDeviceSidebar() {
    const list = el("device-list");
    list.innerHTML = "";
    el("device-count-badge").textContent = String(devicesOrder.length);
    const open = openComments();

    for (const dev of devicesOrder) {
      const devShots = shotsForDevice(dev);
      const screenCount = new Set(devShots.map((s) => s.name)).size;
      const openCount = open.filter((c) => devShots.some((s) => s.id === c.shot_id)).length;
      const sample = devShots[0];
      const dims = sample && sample.width && sample.height ? `${sample.width}×${sample.height}` : "";
      const iconSrc = deviceIconSrc(dev);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "device-item" + (dev === activeDevice ? " active" : "");
      btn.dataset.device = dev;
      btn.innerHTML = `
        <div class="device-thumb-wrap">
          ${iconSrc ? `<img class="device-thumb" src="${esc(iconSrc)}" alt="${esc(dev)}" />` : ""}
        </div>
        <div class="device-info">
          <div class="device-name">${esc(dev)}</div>
          <div class="device-meta">
            <span>${screenCount} screen${screenCount === 1 ? "" : "s"} · ${devShots.length} shot${devShots.length === 1 ? "" : "s"}</span>
          </div>
          <div class="device-meta">
            ${dims ? `<span>${dims}</span>` : ""}
            ${openCount > 0 ? `<span class="device-open-pill">${openCount} open</span>` : ""}
          </div>
        </div>`;
      btn.onclick = () => selectDevice(dev);
      list.appendChild(btn);
    }
  }

  function renderFilters() {
    const box = el("filters");
    box.innerHTML = "";
    const devShots = shotsForDevice(activeDevice);
    const screens = [...new Set(devShots.map((s) => s.name))];
    const variants = [...new Set(devShots.map((s) => s.variant))];
    const openCount = openComments().filter((c) => devShots.some((s) => s.id === c.shot_id)).length;
    const diffCount = devShots.filter((s) => typeof s.diff_pct === "number" && s.diff_pct > 0.05).length;

    const addGroup = (label, items, key) => {
      if (items.length <= 1) return;
      const g = document.createElement("div");
      g.className = "filter-group";
      const lbl = document.createElement("span");
      lbl.className = "filter-label";
      lbl.textContent = label;
      g.appendChild(lbl);
      for (const val of ["all", ...items]) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "chip" + (filters[key] === val ? " active" : "");
        b.textContent = val === "all" ? "All" : val;
        b.onclick = () => { filters[key] = val; renderFilters(); renderGallery(); };
        g.appendChild(b);
      }
      if (box.childNodes.length > 0) {
        const sep = document.createElement("div");
        sep.className = "filter-sep";
        box.appendChild(sep);
      }
      box.appendChild(g);
    };

    addGroup("Screen", screens, "screen");
    addGroup("Variant", variants, "variant");

    if (openCount > 0 || diffCount > 0) {
      if (box.childNodes.length > 0) {
        const sep = document.createElement("div");
        sep.className = "filter-sep";
        box.appendChild(sep);
      }
      const g = document.createElement("div");
      g.className = "filter-group";
      if (openCount > 0) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "chip" + (filters.commentedOnly ? " active" : "");
        b.textContent = `💬 Commented (${openCount})`;
        b.onclick = () => { filters.commentedOnly = !filters.commentedOnly; renderFilters(); renderGallery(); };
        g.appendChild(b);
      }
      if (diffCount > 0) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "chip" + (filters.changedOnly ? " active" : "");
        b.textContent = `Δ Changed (${diffCount})`;
        b.onclick = () => { filters.changedOnly = !filters.changedOnly; renderFilters(); renderGallery(); };
        g.appendChild(b);
      }
      box.appendChild(g);
    }

    const meta = document.createElement("div");
    meta.className = "filter-meta";
    const shown = filteredShots().length;
    meta.innerHTML = `<span>Showing ${shown} of ${devShots.length} on ${esc(activeDevice || "")}</span>`;
    if (isFiltered()) {
      const reset = document.createElement("button");
      reset.type = "button";
      reset.className = "ghost";
      reset.textContent = "Reset";
      reset.onclick = () => {
        filters.screen = "all"; filters.variant = "all";
        filters.commentedOnly = false; filters.changedOnly = false;
        renderFilters(); renderGallery();
      };
      meta.appendChild(reset);
    }
    box.appendChild(meta);
  }

  function renderPinOverlayHtml(shotComments) {
    return shotComments
      .map((c) => {
        const num = esc(String(c.id).replace(/^c/, ""));
        const res = c.status === "resolved" ? "resolved" : "";
        if (c.rect) {
          const r = c.rect;
          return `<div class="rect-box tag-${esc(c.tag)} ${res}" style="left:${(r.x * 100).toFixed(2)}%;top:${(r.y * 100).toFixed(2)}%;width:${(r.w * 100).toFixed(2)}%;height:${(r.h * 100).toFixed(2)}%"><div class="rect-badge">${num}</div></div>`;
        }
        if (c.x !== null && c.y !== null && c.x !== undefined && c.y !== undefined) {
          return `<div class="pin tag-${esc(c.tag)} ${res}" style="left:${(c.x * 100).toFixed(2)}%;top:${(c.y * 100).toFixed(2)}%">${num}</div>`;
        }
        return "";
      })
      .join("");
  }

  function makeCard(shot) {
    const card = document.createElement("article");
    card.className = "card";
    const shotComments = feedback.comments.filter((c) => c.shot_id === shot.id);
    const openShotCount = shotComments.filter((c) => c.status !== "resolved").length;
    const diffBadge = typeof shot.diff_pct === "number" && shot.diff_pct > 0
      ? `<span class="diff-pill">${shot.diff_pct}% diff</span>` : "";
    const blankBadge = shot.blank ? `<span class="warn-pill">blank?</span>` : "";
    const noteText = openShotCount > 0
      ? `<span class="note-pill">${openShotCount} open</span>`
      : `${shotComments.length} note${shotComments.length === 1 ? "" : "s"}`;

    card.innerHTML = `
      <div class="card-head">
        <div style="min-width:0">
          <div class="card-title">${esc(shot.name)}</div>
          <div class="card-meta">${shot.width}×${shot.height}</div>
        </div>
        <div class="pill-row">
          ${blankBadge}
          ${diffBadge}
          <span class="var-pill ${variantPillClass(shot.variant)}">${esc(shot.variant)}</span>
        </div>
      </div>
      <div class="img-wrap"><img loading="lazy" src="${esc(shot.image)}" alt="${esc(shot.id)}" />${renderPinOverlayHtml(shotComments)}</div>
      <div class="card-foot">
        <span>${noteText}</span>
        <span>${Math.round((shot.bytes || 0) / 1024)} KB</span>
      </div>`;
    card.querySelector(".img-wrap").onclick = () => openModal(shot);
    return card;
  }

  function renderGallery() {
    const gallery = el("gallery");
    gallery.innerHTML = "";
    const devShots = shotsForDevice(activeDevice);
    if (activeDevice && devShots.length) {
      const sample = devShots[0];
      const iconSrc = deviceIconSrc(activeDevice);
      const screenTotal = new Set(devShots.map((s) => s.name)).size;
      const variantTotal = [...new Set(devShots.map((s) => s.variant))].join(" · ");
      const banner = document.createElement("div");
      banner.className = "device-banner";
      banner.innerHTML = `
        <div class="device-banner-left">
          ${iconSrc ? `<img class="device-banner-thumb" src="${esc(iconSrc)}" alt="${esc(activeDevice)}" />` : ""}
          <div>
            <h2 class="device-banner-title">${esc(activeDevice)}</h2>
            <div class="device-banner-sub">${sample.width}×${sample.height} · ${screenTotal} screen${screenTotal === 1 ? "" : "s"} · ${esc(variantTotal)}</div>
          </div>
        </div>
        <div class="title-wrap">
          <span class="badge">${devShots.length} shot${devShots.length === 1 ? "" : "s"}</span>
        </div>`;
      gallery.appendChild(banner);
    }

    const shots = filteredShots();
    if (!shots.length) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "No screenshots match the current filters on this device.";
      gallery.appendChild(empty);
      return;
    }

    const screenOrder = [];
    const byScreen = new Map();
    for (const s of shots) {
      if (!byScreen.has(s.name)) {
        screenOrder.push(s.name);
        byScreen.set(s.name, []);
      }
      byScreen.get(s.name).push(s);
    }

    for (const screenName of screenOrder) {
      const group = byScreen.get(screenName);
      const sec = document.createElement("section");
      const openInSec = feedback.comments.filter(
        (c) => c.status !== "resolved" && group.some((s) => s.id === c.shot_id)
      ).length;
      const argsList = Array.isArray(group[0].args) && group[0].args.length
        ? `<span class="args-pill">${esc(group[0].args.join(" "))}</span>` : "";
      const openBadge = openInSec > 0
        ? `<span class="badge has-open">${openInSec} open</span>` : "";

      sec.innerHTML = `
        <div class="section-head">
          <div class="section-title-wrap">
            <h2 class="section-title">${esc(screenName)}</h2>
            ${argsList}
          </div>
          <div class="title-wrap">
            ${openBadge}
            <span class="badge">${group.length} shot${group.length === 1 ? "" : "s"}</span>
          </div>
        </div>
        <div class="grid"></div>`;
      const grid = sec.querySelector(".grid");
      for (const shot of group) grid.appendChild(makeCard(shot));
      gallery.appendChild(sec);
    }
  }

  function syncUrlShot(shotId) {
    try {
      const url = new URL(window.location.href);
      if (shotId) url.searchParams.set("shot", shotId);
      else url.searchParams.delete("shot");
      window.history.replaceState(null, "", url.toString());
    } catch {}
  }

  function modalNavigationPlan() {
    if (!activeShot) return { mode: "screen", items: [], pos: -1 };
    const list = filteredShots().filter((s) => s.device === activeShot.device);
    const pool = list.length ? list : shotsForDevice(activeShot.device);
    const screens = [...new Set(pool.map((s) => s.name))];
    if (screens.length > 1) {
      const pos = screens.indexOf(activeShot.name);
      return { mode: "screen", items: screens, pool, pos };
    }
    const pos = pool.findIndex((s) => s.id === activeShot.id);
    return { mode: "shot", items: pool, pool, pos };
  }

  function renderModalSwitchers() {
    if (!activeShot) return;
    const sameDevice = shotsForDevice(activeShot.device);
    const sameScreen = sameDevice.filter((s) => s.name === activeShot.name);
    const variants = [...new Set(sameScreen.map((s) => s.variant))];
    const nav = modalNavigationPlan();

    const screenSelect = el("modal-screen-switch");
    const allDeviceScreens = [...new Set(sameDevice.map((s) => s.name))];
    if (allDeviceScreens.length > 1) {
      screenSelect.style.display = "inline-block";
      screenSelect.innerHTML = allDeviceScreens
        .map((name) => `<option value="${esc(name)}"${name === activeShot.name ? " selected" : ""}>${esc(name)}</option>`)
        .join("");
      el("modal-title").style.display = "none";
    } else {
      screenSelect.style.display = "none";
      el("modal-title").style.display = "inline";
      el("modal-title").textContent = activeShot.name;
    }

    const devPill = el("modal-device-pill");
    const iconSrc = deviceIconSrc(activeShot.device);
    devPill.innerHTML = `${iconSrc ? `<img src="${esc(iconSrc)}" alt="" />` : ""}<span>${esc(activeShot.device)}</span>`;

    const varBox = el("modal-variant-switch");
    varBox.innerHTML = "";
    if (variants.length > 1) {
      varBox.style.display = "inline-flex";
      variants.forEach((v, idx) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "seg-btn" + (v === activeShot.variant ? " active" : "");
        b.textContent = v;
        b.title = `Press ${idx + 1} to switch`;
        b.onclick = () => {
          const target = sameScreen.find((s) => s.variant === v);
          if (target) openModal(target);
        };
        varBox.appendChild(b);
      });
    } else {
      varBox.style.display = "none";
    }

    el("nav-counter").textContent = nav.pos >= 0 ? `${nav.pos + 1} / ${nav.items.length}` : "";
    el("btn-prev").disabled = nav.pos <= 0;
    el("btn-next").disabled = nav.pos < 0 || nav.pos >= nav.items.length - 1;
  }

  function updateModalView() {
    if (!activeShot) return;
    const canvasBox = el("canvas-box");
    const sbsBox = el("sbs-box");
    const overlay = el("compare-overlay");
    const line = el("compare-line");
    const slider = el("compare-slider");
    const tagL = el("compare-tag-left");
    const tagR = el("compare-tag-right");

    for (const b of document.querySelectorAll("#modal-compare-switch .seg-btn")) {
      b.classList.toggle("active", b.dataset.mode === viewMode);
    }

    if (viewMode === "sbs" && activeShot.baseline_image) {
      canvasBox.style.display = "none";
      sbsBox.classList.add("active");
      el("sbs-before").src = activeShot.baseline_image;
      el("sbs-after").src = activeShot.image;
      slider.style.display = "none";
      return;
    }

    canvasBox.style.display = "inline-block";
    sbsBox.classList.remove("active");

    if (viewMode === "diff" && activeShot.diff_image) {
      el("modal-img").src = activeShot.diff_image;
      overlay.style.display = "none"; line.style.display = "none"; slider.style.display = "none";
      tagL.style.display = "none"; tagR.style.display = "none";
    } else if (viewMode === "compare" && activeShot.baseline_image) {
      el("modal-img").src = activeShot.image;
      el("compare-img").src = activeShot.baseline_image;
      const pct = slider.value;
      overlay.style.display = "block";
      overlay.style.clipPath = `inset(0 ${100 - pct}% 0 0)`;
      line.style.display = "block";
      line.style.left = pct + "%";
      slider.style.display = "inline-block";
      tagL.style.display = "block";
      tagR.style.display = "block";
    } else {
      el("modal-img").src = activeShot.image;
      overlay.style.display = "none"; line.style.display = "none"; slider.style.display = "none";
      tagL.style.display = "none"; tagR.style.display = "none";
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
      const hi = c.id === highlightedCommentId ? "highlighted" : "";
      if (c.rect) {
        const r = c.rect;
        const d = document.createElement("div");
        d.className = `rect-box tag-${c.tag} ${res} ${hi}`;
        d.style.left = (r.x * 100).toFixed(2) + "%";
        d.style.top = (r.y * 100).toFixed(2) + "%";
        d.style.width = (r.w * 100).toFixed(2) + "%";
        d.style.height = (r.h * 100).toFixed(2) + "%";
        d.innerHTML = `<div class="rect-badge">${esc(num)}</div>`;
        box.appendChild(d);
      } else if (c.x !== null && c.y !== null && c.x !== undefined && c.y !== undefined) {
        const p = document.createElement("div");
        p.className = `pin tag-${c.tag} ${res} ${hi}`;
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

    const items = sidebarScope === "all"
      ? openComments()
      : feedback.comments.filter((c) => c.shot_id === activeShot.id);

    for (const b of document.querySelectorAll("#sidebar-scope .seg-btn")) {
      b.classList.toggle("active", b.dataset.scope === sidebarScope);
    }

    if (!items.length) {
      list.innerHTML = `<div style="font-size:12px;color:var(--muted)">${
        sidebarScope === "all" ? "No open comments across this run." : "No comments yet on this shot."
      }</div>`;
      return;
    }

    for (const c of items) {
      const div = document.createElement("div");
      const isOtherShot = c.shot_id !== activeShot.id;
      div.className = "comment-item" + (c.status === "resolved" ? " resolved" : "") + (isOtherShot ? " jumpable" : "");
      const emoji = TAG_EMOJI[c.tag] || "🐛";
      const loc = c.rect
        ? `area ${(c.rect.w * 100).toFixed(0)}%×${(c.rect.h * 100).toFixed(0)}%`
        : (c.x !== null && c.y !== null && c.x !== undefined && c.y !== undefined)
          ? `(${c.x.toFixed(2)}, ${c.y.toFixed(2)})`
          : "shot";
      const shotTag = sidebarScope === "all"
        ? `<div class="comment-shot-tag">${esc(c.shot_id)}</div>` : "";
      div.innerHTML = `
        ${shotTag}
        <div class="comment-head">
          <span><strong>#${esc(c.id)}</strong> ${emoji} · ${loc}</span>
          <span class="comment-actions">
            <button type="button" data-act="toggle">${c.status === "resolved" ? "Reopen" : "Resolve"}</button>
            <button type="button" data-act="del">×</button>
          </span>
        </div>
        <div class="comment-body"></div>`;
      div.querySelector(".comment-body").textContent = c.note;

      if (!isOtherShot) {
        div.onmouseenter = () => { highlightedCommentId = c.id; renderModalPins(); };
        div.onmouseleave = () => { if (highlightedCommentId === c.id) { highlightedCommentId = null; renderModalPins(); } };
      } else {
        div.onclick = (e) => {
          if (e.target.closest("button")) return;
          const target = manifest.shots.find((s) => s.id === c.shot_id);
          if (target) openModal(target);
        };
      }

      div.querySelector('[data-act="toggle"]').onclick = () => {
        c.status = c.status === "resolved" ? "open" : "resolved";
        persist(); renderComments(); renderModalPins(); renderDeviceSidebar(); renderFilters(); renderGallery();
      };
      div.querySelector('[data-act="del"]').onclick = () => {
        feedback.comments = feedback.comments.filter((x) => x.id !== c.id);
        persist(); renderComments(); renderModalPins(); renderDeviceSidebar(); renderFilters(); renderGallery();
      };
      list.appendChild(div);
    }
  }

  function openModal(shot) {
    if (shot.device && shot.device !== activeDevice) {
      selectDevice(shot.device);
    }
    activeShot = shot;
    highlightedCommentId = null;
    clearPendingSelection();
    if (viewMode !== "current" && !shot.baseline_image && !shot.diff_image) viewMode = "current";
    if (viewMode === "diff" && !shot.diff_image) viewMode = "current";
    if ((viewMode === "compare" || viewMode === "sbs") && !shot.baseline_image) viewMode = "current";

    const hasCompare = Boolean(shot.baseline_image || shot.diff_image);
    el("modal-compare-switch").style.display = hasCompare ? "inline-flex" : "none";
    el("btn-view-compare").style.display = shot.baseline_image ? "inline-block" : "none";
    el("btn-view-sbs").style.display = shot.baseline_image ? "inline-block" : "none";
    el("btn-view-diff").style.display = shot.diff_image ? "inline-block" : "none";

    el("modal").classList.add("open");
    syncUrlShot(shot.id);
    renderModalSwitchers();
    updateModalView();
    renderComments();
  }

  function closeModal() {
    el("modal").classList.remove("open");
    activeShot = null;
    highlightedCommentId = null;
    clearPendingSelection();
    syncUrlShot(null);
  }

  function stepShot(delta) {
    if (!activeShot) return;
    const nav = modalNavigationPlan();
    const nextIdx = nav.pos + delta;
    if (nextIdx < 0 || nextIdx >= nav.items.length) return;
    if (nav.mode === "screen") {
      const targetScreen = nav.items[nextIdx];
      const candidates = nav.pool.filter((s) => s.name === targetScreen);
      const target = candidates.find((s) => s.variant === activeShot.variant) || candidates[0];
      if (target) openModal(target);
    } else {
      const target = nav.items[nextIdx];
      if (target) openModal(target);
    }
  }

  el("modal-screen-switch").onchange = (e) => {
    if (!activeShot) return;
    const targetScreen = e.target.value;
    const sameDevice = shotsForDevice(activeShot.device).filter((s) => s.name === targetScreen);
    const target = sameDevice.find((s) => s.variant === activeShot.variant) || sameDevice[0];
    if (target) openModal(target);
  };

  el("btn-close").onclick = closeModal;
  el("btn-prev").onclick = () => stepShot(-1);
  el("btn-next").onclick = () => stepShot(1);
  el("compare-slider").oninput = updateModalView;

  el("comment-count-badge").onclick = () => {
    const open = openComments();
    if (!open.length) { toast("No open comments yet"); return; }
    sidebarScope = "all";
    const onActive = open.find((c) => shotsForDevice(activeDevice).some((s) => s.id === c.shot_id));
    const targetId = (onActive || open[0]).shot_id;
    const firstShot = manifest.shots.find((s) => s.id === targetId) || manifest.shots[0];
    if (firstShot) openModal(firstShot);
  };

  for (const btn of document.querySelectorAll("#modal-compare-switch .seg-btn")) {
    btn.onclick = () => { viewMode = btn.dataset.mode; updateModalView(); };
  }
  for (const btn of document.querySelectorAll("#sidebar-scope .seg-btn")) {
    btn.onclick = () => { sidebarScope = btn.dataset.scope; renderComments(); };
  }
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
    if (e.button !== 0 || viewMode === "sbs") return;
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

  function submitComment() {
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
    persist(); renderComments(); renderModalPins(); renderDeviceSidebar(); renderFilters(); renderGallery();
  }

  el("btn-add-comment").onclick = submitComment;
  el("comment-note").addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      submitComment();
    }
  });

  el("btn-copy").onclick = async () => {
    persist(false);
    try {
      await navigator.clipboard.writeText(JSON.stringify(feedback, null, 2));
      toast("Feedback JSON copied");
    } catch {
      toast("Copy failed — use Save HTML");
    }
  };

  async function copyAgentPrompt() {
    persist(false);
    const open = openComments();
    if (!open.length) {
      toast("Add at least one open comment first");
      return;
    }
    const cleanUrl = window.location.protocol.startsWith("http")
      ? `${window.location.origin}${window.location.pathname}`
      : manifest.run_id;
    const compactComments = open.map((c) => {
      const out = { id: c.id, shot_id: c.shot_id, tag: c.tag, note: c.note };
      if (c.rect) out.rect = c.rect;
      else if (c.x !== null && c.y !== null && c.x !== undefined && c.y !== undefined) {
        out.x = c.x;
        out.y = c.y;
      }
      return out;
    });
    const payload = { run_id: manifest.run_id, comments: compactComments };
    const lines = [
      `Address the following mproof visual review feedback for \`${cleanUrl}\`:`,
      "",
      ...open.map((c) => `- **${c.id}** ${TAG_EMOJI[c.tag] || "🐛"} \`${c.shot_id}\`: ${c.note}`),
      "",
      "Inspect the labeled `crops_sheet` (or individual `crop_path`/`image_path`) without reading HTML:",
      "```bash",
      `mproof extract ${cleanUrl} --feedback-json - --crop <<'EOF'`,
      JSON.stringify(payload),
      "EOF",
      "```",
      `After fixing, re-capture with \`--baseline ${manifest.run_id}\`.`,
    ];
    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      toast(`Copied agent prompt (${open.length} open comment${open.length === 1 ? "" : "s"})`);
    } catch {
      toast("Copy failed — use Save HTML");
    }
  }

  el("btn-copy-prompt").onclick = copyAgentPrompt;
  el("btn-modal-copy-prompt").onclick = copyAgentPrompt;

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
    persist(false);
    const html = buildCleanHtml();
    const blob = new Blob([html], { type: "text/html;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${manifest.run_id}-feedback.html`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    toast(`Saved ${manifest.run_id}-feedback.html`);
  };

  document.addEventListener("keydown", (e) => {
    if (!activeShot) return;
    const inField = e.target && (e.target.tagName === "TEXTAREA" || e.target.tagName === "INPUT" || e.target.tagName === "SELECT");
    if (e.key === "Escape") {
      if (pendingPin || pendingRect) clearPendingSelection();
      else closeModal();
      return;
    }
    if (inField) return;
    if (e.key === "ArrowLeft") { e.preventDefault(); stepShot(-1); }
    else if (e.key === "ArrowRight") { e.preventDefault(); stepShot(1); }
    else if (e.key >= "1" && e.key <= "9") {
      const buttons = document.querySelectorAll("#modal-variant-switch .seg-btn");
      const target = buttons[Number(e.key) - 1];
      if (target) target.click();
    }
  });

  el("run-id-badge").textContent = manifest.run_id;
  el("scale-badge").textContent = `scale: ${manifest.scale}`;
  persist(false);
  renderDeviceSidebar();
  renderFilters();
  renderGallery();
  const initialShot = new URLSearchParams(window.location.search).get("shot");
  if (initialShot) {
    const match = manifest.shots.find((s) => s.id === initialShot);
    if (match) openModal(match);
  }
})();
