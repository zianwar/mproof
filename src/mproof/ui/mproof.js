(() => {
  const root = document.getElementById("mproof-root");
  if (!root) return;

  // Enforce viewport lock for already-published HTML runs so iOS Safari never auto-zooms on focus
  const vpMeta = document.querySelector('meta[name="viewport"]');
  if (vpMeta) {
    vpMeta.setAttribute("content", "width=device-width,initial-scale=1,maximum-scale=1,viewport-fit=cover");
  }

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
      <button type="button" class="mobile-opts-btn mobile-only" id="btn-mobile-opts" aria-label="View options" aria-expanded="false" style="display:none">light ▾</button>
      <div class="toolbar-right" id="toolbar-right">
        <span class="opts-popover-label" id="opts-var-label" style="display:none">Variant</span>
        <div class="seg-group" id="modal-variant-switch" style="display:none"></div>
        <span class="opts-popover-label" id="opts-cmp-label" style="display:none">Compare</span>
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
        <div class="compare-line" id="compare-line" style="display:none" role="slider" aria-label="Drag to compare before and after" tabindex="0">
          <div class="compare-handle" aria-hidden="true">↔</div>
        </div>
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
  <div class="mobile-sheet-backdrop" id="mobile-sheet-backdrop"></div>
  <div class="mobile-tool-dock hidden" id="mobile-tool-dock" role="toolbar" aria-label="Canvas tool">
    <button type="button" class="tool-btn active" data-tool="swipe" aria-label="Swipe between screens" title="Swipe">
      <span class="tool-icon">👆</span>
      <span class="tool-label">Swipe</span>
    </button>
    <button type="button" class="tool-btn" data-tool="pin" aria-label="Tap to drop a pin" title="Pin">
      <span class="tool-icon">📍</span>
      <span class="tool-label">Pin</span>
    </button>
    <button type="button" class="tool-btn" data-tool="area" aria-label="Drag to draw an area" title="Area">
      <span class="tool-icon">▭</span>
      <span class="tool-label">Area</span>
    </button>
  </div>
  <button type="button" class="mobile-fab" id="mobile-fab" aria-label="Show comments">
    <span>💬</span>
    <span class="mobile-fab-count" id="mobile-fab-count">0</span>
  </button>
  <aside class="sidebar sheet-collapsed" id="modal-sidebar">
    <div class="sidebar-head">
      <h2>Feedback</h2>
      <div class="sidebar-head-right">
        <div class="seg-group" id="sidebar-scope">
          <button type="button" class="seg-btn active" data-scope="shot">This shot</button>
          <button type="button" class="seg-btn" data-scope="all">All open</button>
        </div>
        <button type="button" class="ghost mobile-sheet-btn" id="btn-sheet-expand" title="Expand all comments" aria-label="Expand all comments">All</button>
        <button type="button" class="ghost mobile-sheet-btn" id="btn-sheet-collapse" title="Collapse comments" aria-label="Collapse comments">▾</button>
      </div>
    </div>
    <div class="comment-form">
      <div class="coord-row">
        <div style="font-size:11px;color:var(--muted)" id="pin-coord-label">Shot-level note (click to pin or drag area)</div>
        <button type="button" class="ghost clear-sel-btn" id="btn-clear-selection" style="display:none">Clear</button>
      </div>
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
  let mobileSheetState = "collapsed"; // "collapsed" | "composer" | "expanded"
  let mobileCanvasMode = "swipe"; // "swipe" | "pin" | "area"
  let mobileOptsOpen = false;
  let savedScrollY = 0;
  let focusedCommentId = null;
  const mobileMq = window.matchMedia ? window.matchMedia("(max-width: 900px)") : null;
  const isMobile = () => (mobileMq ? mobileMq.matches : window.innerWidth <= 900);
  const FAB_POS_KEY = "mproof-fab-pos";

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
    updateMobileFab();
  }

  function updateMobileFab() {
    const fab = el("mobile-fab");
    if (!fab) return;
    const totalOpen = openComments().length;
    const shotOpen = activeShot
      ? openComments().filter((c) => c.shot_id === activeShot.id).length
      : totalOpen;
    const countEl = el("mobile-fab-count");
    if (totalOpen > shotOpen) {
      countEl.innerHTML = `${shotOpen} <span class="mobile-fab-sub">/ ${totalOpen}</span>`;
    } else {
      countEl.textContent = String(shotOpen);
    }
    fab.classList.toggle("has-open", totalOpen > 0);
    fab.setAttribute("aria-label", `${shotOpen} open on this shot, ${totalOpen} total open comments`);
    const expandBtn = el("btn-sheet-expand");
    if (expandBtn) {
      expandBtn.textContent = shotOpen > 0 ? `All (${shotOpen})` : "All";
    }
  }

  function clampFabPosition(x, y) {
    const fab = el("mobile-fab");
    const rect = fab.getBoundingClientRect();
    const w = rect.width || 68;
    const h = rect.height || 42;
    const maxX = Math.max(8, window.innerWidth - w - 8);
    const maxY = Math.max(56, window.innerHeight - h - 8);
    return {
      x: Math.max(8, Math.min(maxX, x)),
      y: Math.max(56, Math.min(maxY, y)),
    };
  }

  function restoreFabPosition() {
    const fab = el("mobile-fab");
    if (!fab || !isMobile()) return;
    try {
      const saved = JSON.parse(localStorage.getItem(FAB_POS_KEY) || "null");
      if (saved && typeof saved.x === "number" && typeof saved.y === "number") {
        const pos = clampFabPosition(saved.x, saved.y);
        fab.style.left = pos.x + "px";
        fab.style.top = pos.y + "px";
        fab.style.right = "auto";
        fab.style.bottom = "auto";
      }
    } catch {}
  }

  function updateMobileOptsButton() {
    const btn = el("btn-mobile-opts");
    const pop = el("toolbar-right");
    const varLabel = el("opts-var-label");
    const cmpLabel = el("opts-cmp-label");
    if (!btn || !pop || !activeShot) return;
    const sameScreen = shotsForDevice(activeShot.device).filter((s) => s.name === activeShot.name);
    const hasVariants = new Set(sameScreen.map((s) => s.variant)).size > 1;
    const hasCompare = Boolean(activeShot.baseline_image || activeShot.diff_image);
    const showBtn = isMobile() && (hasVariants || hasCompare);
    btn.style.display = showBtn ? "inline-flex" : "none";
    if (varLabel) varLabel.style.display = isMobile() && hasVariants ? "block" : "none";
    if (cmpLabel) cmpLabel.style.display = isMobile() && hasCompare ? "block" : "none";
    const modeNames = { current: "", compare: " · Slider", sbs: " · SbS", diff: " · Diff" };
    const label = hasVariants
      ? `${activeShot.variant}${modeNames[viewMode] || ""} ▾`
      : `${(viewMode === "current" ? "Compare" : viewMode.toUpperCase())} ▾`;
    btn.textContent = label;
    btn.classList.toggle("open", mobileOptsOpen);
    btn.setAttribute("aria-expanded", String(mobileOptsOpen));
    pop.classList.toggle("popover-open", isMobile() && mobileOptsOpen);
  }

  function setMobileOptsOpen(open) {
    mobileOptsOpen = Boolean(open);
    updateMobileOptsButton();
  }

  function syncBodyScrollLock(locked) {
    if (locked && isMobile()) {
      if (!document.body.classList.contains("modal-open")) {
        savedScrollY = window.scrollY || 0;
        document.body.style.top = `-${savedScrollY}px`;
        document.body.classList.add("modal-open");
      }
    } else if (document.body.classList.contains("modal-open")) {
      document.body.classList.remove("modal-open");
      document.body.style.top = "";
      window.scrollTo(0, savedScrollY);
    }
  }

  function updateSidebarViewport() {
    const sidebar = el("modal-sidebar");
    if (!sidebar) return;
    if (!isMobile() || mobileSheetState === "collapsed" || !window.visualViewport) {
      sidebar.style.bottom = "";
      sidebar.style.maxHeight = "";
      return;
    }
    const vv = window.visualViewport;
    const kbOffset = Math.max(0, window.innerHeight - (vv.height + vv.offsetTop));
    if (kbOffset > 40) {
      sidebar.style.bottom = `${kbOffset + 8}px`;
      sidebar.style.maxHeight = `${Math.max(180, vv.height - 16)}px`;
    } else {
      sidebar.style.bottom = "";
      sidebar.style.maxHeight = "";
    }
  }

  function applyMobileSheetState(nextState) {
    mobileSheetState = nextState;
    const sidebar = el("modal-sidebar");
    const backdrop = el("mobile-sheet-backdrop");
    const fab = el("mobile-fab");
    const dock = el("mobile-tool-dock");
    if (!sidebar || !backdrop || !fab) return;
    sidebar.classList.remove("sheet-collapsed", "sheet-composer", "sheet-expanded");
    if (isMobile()) {
      sidebar.classList.add("sheet-" + mobileSheetState);
      backdrop.classList.toggle("open", mobileSheetState !== "collapsed");
      fab.classList.toggle("hidden", mobileSheetState !== "collapsed");
      if (dock) dock.classList.toggle("hidden", mobileSheetState !== "collapsed");
      if (mobileSheetState === "collapsed") restoreFabPosition();
      else setMobileOptsOpen(false);
    } else {
      backdrop.classList.remove("open");
      fab.classList.add("hidden");
      if (dock) dock.classList.add("hidden");
    }
    updateMobileFab();
    updateSidebarViewport();
  }

  function applyCanvasMode() {
    const box = el("canvas-box");
    if (!box) return;
    const useSwipe = isMobile() && mobileCanvasMode === "swipe";
    box.classList.toggle("swipe-mode", useSwipe);
    box.classList.toggle("pin-mode", !useSwipe);
    for (const b of document.querySelectorAll("#mobile-tool-dock .tool-btn")) {
      b.classList.toggle("active", b.dataset.tool === mobileCanvasMode);
    }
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

    if (screens.length > 1) {
      const g = document.createElement("div");
      g.className = "filter-group";
      const lbl = document.createElement("span");
      lbl.className = "filter-label";
      lbl.textContent = "Screen";
      g.appendChild(lbl);
      const sel = document.createElement("select");
      sel.id = "filter-screen-select";
      sel.className = "screen-select filter-select" + (filters.screen !== "all" ? " active" : "");
      sel.setAttribute("aria-label", "Filter by screen");
      const allOpt = document.createElement("option");
      allOpt.value = "all";
      allOpt.textContent = `All screens (${screens.length})`;
      allOpt.selected = filters.screen === "all";
      sel.appendChild(allOpt);
      for (const name of screens) {
        const opt = document.createElement("option");
        opt.value = name;
        opt.textContent = name;
        opt.selected = filters.screen === name;
        sel.appendChild(opt);
      }
      sel.onchange = () => {
        filters.screen = sel.value;
        renderFilters();
        renderGallery();
      };
      g.appendChild(sel);
      box.appendChild(g);
    }

    if (variants.length > 1) {
      if (box.childNodes.length > 0) {
        const sep = document.createElement("div");
        sep.className = "filter-sep";
        box.appendChild(sep);
      }
      const g = document.createElement("div");
      g.className = "filter-group";
      const lbl = document.createElement("span");
      lbl.className = "filter-label";
      lbl.textContent = "Variant";
      g.appendChild(lbl);
      const pill = document.createElement("div");
      pill.className = "chip-pill-group";
      pill.setAttribute("role", "group");
      pill.setAttribute("aria-label", "Filter by variant");
      for (const val of ["all", ...variants]) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "chip" + (filters.variant === val ? " active" : "");
        b.textContent = val === "all" ? "All" : val;
        b.onclick = () => { filters.variant = val; renderFilters(); renderGallery(); };
        pill.appendChild(b);
      }
      g.appendChild(pill);
      box.appendChild(g);
    }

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
    updateMobileOptsButton();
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
    updateMobileOptsButton();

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
      line.style.display = "flex";
      line.style.left = pct + "%";
      line.setAttribute("aria-valuenow", String(Math.round(Number(pct))));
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

  const DRAG_ICON_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 9l-3 3 3 3M9 5l3-3 3 3M15 19l-3 3-3-3M19 9l3 3-3 3M2 12h20M12 2v20"/></svg>';

  function bindRectDrag(handleEl, boxEl, rectObj, onCommit) {
    let dragState = null;
    let touchId = null;

    function applyMove(clientX, clientY) {
      if (!dragState) return;
      const dx = (clientX - dragState.startX) / dragState.imgW;
      const dy = (clientY - dragState.startY) / dragState.imgH;
      const nx = Math.max(0, Math.min(1 - rectObj.w, dragState.origX + dx));
      const ny = Math.max(0, Math.min(1 - rectObj.h, dragState.origY + dy));
      dragState.curX = nx;
      dragState.curY = ny;
      boxEl.style.left = (nx * 100).toFixed(2) + "%";
      boxEl.style.top = (ny * 100).toFixed(2) + "%";
    }

    function finish(commit) {
      if (!dragState) return;
      const st = dragState;
      dragState = null;
      touchId = null;
      boxEl.classList.remove("dragging");
      window.removeEventListener("pointermove", onPtrMove);
      window.removeEventListener("pointerup", onPtrUp);
      window.removeEventListener("pointercancel", onPtrCancel);
      if (commit && (st.curX !== st.origX || st.curY !== st.origY)) {
        rectObj.x = Number(st.curX.toFixed(4));
        rectObj.y = Number(st.curY.toFixed(4));
        onCommit();
      }
    }

    function start(clientX, clientY) {
      const img = el("modal-img");
      const imgRect = img.getBoundingClientRect();
      if (!imgRect.width || !imgRect.height) return false;
      dragState = {
        startX: clientX,
        startY: clientY,
        origX: rectObj.x,
        origY: rectObj.y,
        curX: rectObj.x,
        curY: rectObj.y,
        imgW: imgRect.width,
        imgH: imgRect.height,
      };
      boxEl.classList.add("dragging");
      return true;
    }

    function onPtrMove(e) { if (e.pointerType !== "touch") applyMove(e.clientX, e.clientY); }
    function onPtrUp(e) { if (e.pointerType !== "touch") finish(true); }
    function onPtrCancel(e) { if (e.pointerType !== "touch") finish(false); }

    handleEl.addEventListener("pointerdown", (e) => {
      if (e.pointerType === "touch") return;
      if (e.pointerType === "mouse" && e.button !== 0) return;
      e.preventDefault();
      e.stopPropagation();
      if (!start(e.clientX, e.clientY)) return;
      window.addEventListener("pointermove", onPtrMove);
      window.addEventListener("pointerup", onPtrUp);
      window.addEventListener("pointercancel", onPtrCancel);
    });
    handleEl.addEventListener("touchstart", (e) => {
      if (e.touches.length !== 1) return;
      e.preventDefault();
      e.stopPropagation();
      const t = e.touches[0];
      if (!start(t.clientX, t.clientY)) return;
      touchId = t.identifier;
    }, { passive: false });
    handleEl.addEventListener("touchmove", (e) => {
      if (touchId === null) return;
      const t = [...e.touches].find((x) => x.identifier === touchId);
      if (!t) return;
      e.preventDefault();
      e.stopPropagation();
      applyMove(t.clientX, t.clientY);
    }, { passive: false });
    handleEl.addEventListener("touchend", (e) => {
      if (touchId === null) return;
      const t = [...e.changedTouches].find((x) => x.identifier === touchId);
      if (!t) return;
      e.preventDefault();
      e.stopPropagation();
      finish(true);
    }, { passive: false });
    handleEl.addEventListener("touchcancel", () => finish(false));
  }

  function bindPinDrag(pinEl, pointObj, onMove, onCommit, onTap) {
    let dragState = null;
    let touchId = null;

    function applyMove(clientX, clientY) {
      if (!dragState) return;
      if (!dragState.moved && Math.hypot(clientX - dragState.startX, clientY - dragState.startY) >= 5) {
        dragState.moved = true;
        pinEl.classList.add("dragging");
      }
      if (!dragState.moved) return;
      const nx = Math.max(0, Math.min(1, (clientX - dragState.imgLeft) / dragState.imgW));
      const ny = Math.max(0, Math.min(1, (clientY - dragState.imgTop) / dragState.imgH));
      dragState.curX = nx;
      dragState.curY = ny;
      pinEl.style.left = (nx * 100).toFixed(2) + "%";
      pinEl.style.top = (ny * 100).toFixed(2) + "%";
      if (onMove) onMove(nx, ny);
    }

    function finish(commit) {
      if (!dragState) return;
      const st = dragState;
      dragState = null;
      touchId = null;
      pinEl.classList.remove("dragging");
      window.removeEventListener("pointermove", onPtrMove);
      window.removeEventListener("pointerup", onPtrUp);
      window.removeEventListener("pointercancel", onPtrCancel);
      if (!commit) return;
      if (st.moved) {
        pointObj.x = Number(st.curX.toFixed(4));
        pointObj.y = Number(st.curY.toFixed(4));
        if (onCommit) onCommit();
      } else if (onTap) {
        onTap();
      }
    }

    function start(clientX, clientY) {
      const img = el("modal-img");
      const imgRect = img.getBoundingClientRect();
      if (!imgRect.width || !imgRect.height) return false;
      dragState = {
        startX: clientX,
        startY: clientY,
        curX: pointObj.x,
        curY: pointObj.y,
        imgLeft: imgRect.left,
        imgTop: imgRect.top,
        imgW: imgRect.width,
        imgH: imgRect.height,
        moved: false,
      };
      return true;
    }

    function onPtrMove(e) { if (e.pointerType !== "touch") applyMove(e.clientX, e.clientY); }
    function onPtrUp(e) { if (e.pointerType !== "touch") finish(true); }
    function onPtrCancel(e) { if (e.pointerType !== "touch") finish(false); }

    pinEl.addEventListener("pointerdown", (e) => {
      if (e.pointerType === "touch") return;
      if (e.pointerType === "mouse" && e.button !== 0) return;
      e.preventDefault();
      e.stopPropagation();
      if (!start(e.clientX, e.clientY)) return;
      window.addEventListener("pointermove", onPtrMove);
      window.addEventListener("pointerup", onPtrUp);
      window.addEventListener("pointercancel", onPtrCancel);
    });
    pinEl.addEventListener("touchstart", (e) => {
      if (e.touches.length !== 1) return;
      e.preventDefault();
      e.stopPropagation();
      const t = e.touches[0];
      if (!start(t.clientX, t.clientY)) return;
      touchId = t.identifier;
    }, { passive: false });
    pinEl.addEventListener("touchmove", (e) => {
      if (touchId === null) return;
      const t = [...e.touches].find((x) => x.identifier === touchId);
      if (!t) return;
      e.preventDefault();
      e.stopPropagation();
      applyMove(t.clientX, t.clientY);
    }, { passive: false });
    pinEl.addEventListener("touchend", (e) => {
      if (touchId === null) return;
      const t = [...e.changedTouches].find((x) => x.identifier === touchId);
      if (!t) return;
      e.preventDefault();
      e.stopPropagation();
      finish(true);
    }, { passive: false });
    pinEl.addEventListener("touchcancel", () => finish(false));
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
        d.innerHTML = `
          <div class="rect-badge" data-cid="${esc(c.id)}">${esc(num)}</div>
          <div class="rect-drag" title="Drag area" aria-label="Drag area">${DRAG_ICON_SVG}</div>
          <button type="button" class="rect-del" title="Delete area" aria-label="Delete area">×</button>`;
        const badge = d.querySelector(".rect-badge");
        badge.onclick = (ev) => {
          ev.stopPropagation();
          focusedCommentId = c.id;
          highlightedCommentId = c.id;
          sidebarScope = "shot";
          renderComments();
          renderModalPins();
          if (isMobile()) applyMobileSheetState("expanded");
        };
        const delBtn = d.querySelector(".rect-del");
        delBtn.onclick = (ev) => {
          ev.stopPropagation();
          feedback.comments = feedback.comments.filter((x) => x.id !== c.id);
          persist(); renderComments(); renderModalPins(); renderDeviceSidebar(); renderFilters(); renderGallery();
        };
        bindRectDrag(d.querySelector(".rect-drag"), d, r, () => {
          persist(); renderComments(); renderModalPins(); renderGallery();
        });
        box.appendChild(d);
      } else if (c.x !== null && c.y !== null && c.x !== undefined && c.y !== undefined) {
        const p = document.createElement("div");
        p.className = `pin tag-${c.tag} ${res} ${hi}`;
        p.style.left = (c.x * 100).toFixed(2) + "%";
        p.style.top = (c.y * 100).toFixed(2) + "%";
        p.textContent = num;
        p.title = "Drag to move pin";
        bindPinDrag(
          p,
          c,
          null,
          () => { persist(); renderComments(); renderModalPins(); renderGallery(); },
          () => {
            focusedCommentId = c.id;
            highlightedCommentId = c.id;
            sidebarScope = "shot";
            renderComments();
            renderModalPins();
            if (isMobile()) applyMobileSheetState("expanded");
          },
        );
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
      d.innerHTML = `
        <div class="rect-drag" title="Drag area" aria-label="Drag area">${DRAG_ICON_SVG}</div>
        <button type="button" class="rect-del" title="Clear area" aria-label="Clear area">×</button>`;
      d.querySelector(".rect-del").onclick = (ev) => {
        ev.stopPropagation();
        clearPendingSelection();
      };
      bindRectDrag(d.querySelector(".rect-drag"), d, pendingRect, () => {
        renderModalPins();
      });
      box.appendChild(d);
    } else if (pendingPin) {
      const p = document.createElement("div");
      p.className = "pin";
      p.style.background = "#ffffff";
      p.style.color = "#111";
      p.style.left = (pendingPin.x * 100).toFixed(2) + "%";
      p.style.top = (pendingPin.y * 100).toFixed(2) + "%";
      p.textContent = "+";
      p.title = "Drag to adjust pin";
      bindPinDrag(
        p,
        pendingPin,
        (nx, ny) => setSelectionLabel(`Pinned at (${nx.toFixed(2)}, ${ny.toFixed(2)})`, true),
        () => {
          setSelectionLabel(`Pinned at (${pendingPin.x.toFixed(2)}, ${pendingPin.y.toFixed(2)})`, true);
          renderModalPins();
        },
        null,
      );
      box.appendChild(p);
    }
  }

  function setSelectionLabel(text, hasSelection) {
    el("pin-coord-label").textContent = text;
    const clearBtn = el("btn-clear-selection");
    if (clearBtn) clearBtn.style.display = hasSelection ? "inline-flex" : "none";
  }

  function clearPendingSelection() {
    pendingPin = null;
    pendingRect = null;
    dragStart = null;
    const msg = isMobile()
      ? (mobileCanvasMode === "area"
        ? "Drag on screenshot to select an area"
        : mobileCanvasMode === "pin"
          ? "Tap screenshot to place a pin"
          : "Shot-level note (pick Pin or Area on left)")
      : "Shot-level note (click to pin or drag area)";
    setSelectionLabel(msg, false);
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
      const isFocused = c.id === focusedCommentId;
      div.className = "comment-item"
        + (c.status === "resolved" ? " resolved" : "")
        + (isOtherShot ? " jumpable" : "")
        + (isFocused ? " focused-comment" : "");
      const emoji = TAG_EMOJI[c.tag] || "🐛";
      const loc = c.rect
        ? `area ${(c.rect.w * 100).toFixed(0)}%×${(c.rect.h * 100).toFixed(0)}%`
        : (c.x !== null && c.y !== null && c.x !== undefined && c.y !== undefined)
          ? `(${c.x.toFixed(2)}, ${c.y.toFixed(2)})`
          : "shot";
      const shotTag = sidebarScope === "all"
        ? `<div class="comment-shot-tag">${esc(c.shot_id)}</div>` : "";
      div.innerHTML = `
        <div class="comment-top">
          <div class="comment-meta-col">
            ${shotTag}
            <div class="comment-meta-line"><strong>#${esc(c.id)}</strong> ${emoji} · ${loc}</div>
          </div>
          <span class="comment-actions">
            <button type="button" data-act="toggle">${c.status === "resolved" ? "Reopen" : "Resolve"}</button>
            <button type="button" data-act="del">×</button>
          </span>
        </div>
        <div class="comment-body" title="Click to edit"></div>`;
      const bodyEl = div.querySelector(".comment-body");
      bodyEl.textContent = c.note;

      function startEditComment(ev) {
        ev.stopPropagation();
        if (div.querySelector(".comment-edit-input")) return;
        const prevNote = c.note;
        const ta = document.createElement("textarea");
        ta.className = "comment-edit-input";
        ta.value = c.note;
        ta.setAttribute("aria-label", `Edit comment ${c.id}`);
        const autoSize = () => {
          ta.style.height = "auto";
          ta.style.height = `${Math.max(44, ta.scrollHeight)}px`;
        };
        bodyEl.replaceWith(ta);
        autoSize();
        ta.focus();
        ta.setSelectionRange(ta.value.length, ta.value.length);

        ta.addEventListener("click", (e) => e.stopPropagation());
        ta.addEventListener("input", () => {
          autoSize();
          const trimmed = ta.value.trim();
          if (trimmed) {
            c.note = trimmed;
            persist();
          }
        });
        ta.addEventListener("keydown", (e) => {
          if (e.key === "Escape") {
            e.preventDefault();
            e.stopPropagation();
            ta.blur();
          } else if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
            e.preventDefault();
            e.stopPropagation();
            ta.blur();
          }
        });
        ta.addEventListener("blur", () => {
          const trimmed = ta.value.trim();
          c.note = trimmed || prevNote;
          persist();
          bodyEl.textContent = c.note;
          ta.replaceWith(bodyEl);
        });
      }
      bodyEl.onclick = startEditComment;

      if (!isOtherShot) {
        div.onmouseenter = () => { highlightedCommentId = c.id; renderModalPins(); };
        div.onmouseleave = () => { if (highlightedCommentId === c.id) { highlightedCommentId = null; renderModalPins(); } };
      } else {
        div.onclick = (e) => {
          if (e.target.closest("button, textarea, .comment-body")) return;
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
      if (isFocused) {
        requestAnimationFrame(() => div.scrollIntoView({ block: "nearest", behavior: "smooth" }));
      }
    }
  }

  function openModal(shot) {
    if (shot.device && shot.device !== activeDevice) {
      selectDevice(shot.device);
    }
    activeShot = shot;
    highlightedCommentId = null;
    focusedCommentId = null;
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
    syncBodyScrollLock(true);
    setMobileOptsOpen(false);
    syncUrlShot(shot.id);
    applyCanvasMode();
    applyMobileSheetState(isMobile() ? "collapsed" : "expanded");
    renderModalSwitchers();
    updateModalView();
    renderComments();
  }

  function closeModal() {
    el("modal").classList.remove("open");
    syncBodyScrollLock(false);
    setMobileOptsOpen(false);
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
  el("btn-mobile-opts").onclick = (e) => {
    e.stopPropagation();
    setMobileOptsOpen(!mobileOptsOpen);
  };
  el("btn-clear-selection").onclick = clearPendingSelection;
  el("btn-sheet-collapse").onclick = () => applyMobileSheetState("collapsed");
  el("btn-sheet-expand").onclick = () => applyMobileSheetState("expanded");
  el("mobile-sheet-backdrop").onclick = () => applyMobileSheetState("collapsed");
  el("btn-prev").onclick = () => stepShot(-1);
  el("btn-next").onclick = () => stepShot(1);
  el("compare-slider").oninput = updateModalView;

  document.addEventListener("click", (e) => {
    if (!mobileOptsOpen) return;
    if (e.target.closest("#toolbar-right") || e.target.closest("#btn-mobile-opts")) return;
    setMobileOptsOpen(false);
  });

  for (const btn of document.querySelectorAll("#mobile-tool-dock .tool-btn")) {
    btn.onclick = () => {
      mobileCanvasMode = btn.dataset.tool;
      setMobileOptsOpen(false);
      applyCanvasMode();
      if (!pendingPin && !pendingRect) clearPendingSelection();
      toast(
        mobileCanvasMode === "area"
          ? "Area tool — drag on screenshot"
          : mobileCanvasMode === "pin"
            ? "Pin tool — tap screenshot"
            : "Swipe tool — swipe left/right",
      );
    };
  }

  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", updateSidebarViewport);
    window.visualViewport.addEventListener("scroll", updateSidebarViewport);
  }

  // Draggable floating comments pill (mobile) — track on window so fast drags never drop
  const mobileFab = el("mobile-fab");
  let fabDrag = null;
  function onFabMove(e) {
    if (!fabDrag || e.pointerId !== fabDrag.id) return;
    const dx = e.clientX - fabDrag.startX;
    const dy = e.clientY - fabDrag.startY;
    if (!fabDrag.moved && Math.hypot(dx, dy) >= 8) {
      fabDrag.moved = true;
      mobileFab.classList.add("dragging");
    }
    if (fabDrag.moved) {
      const pos = clampFabPosition(fabDrag.origLeft + dx, fabDrag.origTop + dy);
      mobileFab.style.left = pos.x + "px";
      mobileFab.style.top = pos.y + "px";
      mobileFab.style.right = "auto";
      mobileFab.style.bottom = "auto";
    }
  }
  function endFabDrag(e, cancelled) {
    if (!fabDrag || (e && e.pointerId !== fabDrag.id)) return;
    const wasMoved = fabDrag.moved;
    mobileFab.classList.remove("dragging");
    window.removeEventListener("pointermove", onFabMove);
    window.removeEventListener("pointerup", onFabUp);
    window.removeEventListener("pointercancel", onFabCancel);
    fabDrag = null;
    if (cancelled) return;
    if (wasMoved) {
      const rect = mobileFab.getBoundingClientRect();
      try { localStorage.setItem(FAB_POS_KEY, JSON.stringify({ x: Math.round(rect.left), y: Math.round(rect.top) })); } catch {}
    } else {
      focusedCommentId = null;
      applyMobileSheetState("expanded");
    }
  }
  function onFabUp(e) { endFabDrag(e, false); }
  function onFabCancel(e) { endFabDrag(e, true); }
  mobileFab.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    const rect = mobileFab.getBoundingClientRect();
    fabDrag = {
      id: e.pointerId,
      startX: e.clientX,
      startY: e.clientY,
      origLeft: rect.left,
      origTop: rect.top,
      moved: false,
    };
    window.addEventListener("pointermove", onFabMove);
    window.addEventListener("pointerup", onFabUp);
    window.addEventListener("pointercancel", onFabCancel);
  });

  if (mobileMq && mobileMq.addEventListener) {
    mobileMq.addEventListener("change", () => {
      applyCanvasMode();
      syncBodyScrollLock(Boolean(activeShot));
      updateMobileOptsButton();
      if (activeShot) {
        applyMobileSheetState(isMobile() ? mobileSheetState : "expanded");
        if (!pendingPin && !pendingRect) clearPendingSelection();
      }
    });
  }
  window.addEventListener("resize", () => {
    if (isMobile() && mobileSheetState === "collapsed" && activeShot) restoreFabPosition();
    updateSidebarViewport();
  });

  el("comment-count-badge").onclick = () => {
    const open = openComments();
    if (!open.length) { toast("No open comments yet"); return; }
    sidebarScope = "all";
    const onActive = open.find((c) => shotsForDevice(activeDevice).some((s) => s.id === c.shot_id));
    const targetId = (onActive || open[0]).shot_id;
    const firstShot = manifest.shots.find((s) => s.id === targetId) || manifest.shots[0];
    if (firstShot) {
      openModal(firstShot);
      if (isMobile()) applyMobileSheetState("expanded");
    }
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

  function normClientPoint(clientX, clientY) {
    const img = el("modal-img");
    const rect = img.getBoundingClientRect();
    if (!rect.width || !rect.height) return null;
    return {
      x: Math.max(0, Math.min(1, (clientX - rect.left) / rect.width)),
      y: Math.max(0, Math.min(1, (clientY - rect.top) / rect.height)),
      px: clientX,
      py: clientY,
    };
  }

  const canvasBox = el("canvas-box");
  let activeTouchId = null;

  function startCanvasGesture(clientX, clientY) {
    if (viewMode === "sbs") return false;
    setMobileOptsOpen(false);
    const pt = normClientPoint(clientX, clientY);
    if (!pt) return false;
    dragStart = pt;
    pendingPin = null;
    pendingRect = null;
    return true;
  }

  function moveCanvasGesture(clientX, clientY) {
    if (!dragStart) return;
    if (isMobile() && mobileCanvasMode !== "area") return;
    const pt = normClientPoint(clientX, clientY);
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
      setSelectionLabel(`Selected area (${(w * 100).toFixed(0)}% × ${(h * 100).toFixed(0)}%)`, true);
      renderModalPins();
    }
  }

  function endCanvasGesture(clientX, clientY) {
    if (!dragStart) return;
    const pt = normClientPoint(clientX, clientY) || { x: dragStart.x, y: dragStart.y, px: clientX, py: clientY };
    const rawDx = clientX - dragStart.px;
    const rawDy = clientY - dragStart.py;
    const absDx = Math.abs(rawDx);
    const absDy = Math.abs(rawDy);
    const hadRect = Boolean(pendingRect);
    dragStart = null;

    if (isMobile()) {
      if (mobileCanvasMode === "swipe") {
        if (absDx >= 44 && absDx > absDy * 1.25) {
          stepShot(rawDx < 0 ? 1 : -1);
        }
        return;
      }
      if (mobileCanvasMode === "pin") {
        if (absDx < 16 && absDy < 16) {
          pendingPin = { x: Number(pt.x.toFixed(4)), y: Number(pt.y.toFixed(4)) };
          pendingRect = null;
          setSelectionLabel(`Pinned at (${pendingPin.x.toFixed(2)}, ${pendingPin.y.toFixed(2)})`, true);
          renderModalPins();
          applyMobileSheetState("composer");
        }
        return;
      }
      // mobileCanvasMode === "area"
      if (hadRect) {
        applyMobileSheetState("composer");
      } else if (absDx < 12 && absDy < 12) {
        pendingPin = { x: Number(pt.x.toFixed(4)), y: Number(pt.y.toFixed(4)) };
        pendingRect = null;
        setSelectionLabel(`Pinned at (${pendingPin.x.toFixed(2)}, ${pendingPin.y.toFixed(2)})`, true);
        renderModalPins();
        applyMobileSheetState("composer");
      }
      return;
    }

    if (absDx < 6 && absDy < 6) {
      pendingPin = { x: Number(pt.x.toFixed(4)), y: Number(pt.y.toFixed(4)) };
      pendingRect = null;
      setSelectionLabel(`Pinned at (${pendingPin.x.toFixed(2)}, ${pendingPin.y.toFixed(2)})`, true);
      renderModalPins();
    }
    el("comment-note").focus();
  }

  // Draggable vertical divider in Slider compare mode (touch + pointer)
  const compareLine = el("compare-line");
  let compareDragActive = false;
  let compareTouchId = null;

  function setCompareFromClientX(clientX) {
    const img = el("modal-img");
    const rect = img.getBoundingClientRect();
    if (!rect.width) return;
    const pct = Math.max(0, Math.min(100, ((clientX - rect.left) / rect.width) * 100));
    el("compare-slider").value = pct.toFixed(1);
    updateModalView();
  }

  function onComparePointerMove(e) {
    if (!compareDragActive || e.pointerType === "touch") return;
    setCompareFromClientX(e.clientX);
  }
  function onComparePointerUp(e) {
    if (e.pointerType === "touch") return;
    compareDragActive = false;
    compareLine.classList.remove("dragging");
    window.removeEventListener("pointermove", onComparePointerMove);
    window.removeEventListener("pointerup", onComparePointerUp);
    window.removeEventListener("pointercancel", onComparePointerUp);
  }
  compareLine.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "touch") return;
    if (e.pointerType === "mouse" && e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    compareDragActive = true;
    compareLine.classList.add("dragging");
    setCompareFromClientX(e.clientX);
    window.addEventListener("pointermove", onComparePointerMove);
    window.addEventListener("pointerup", onComparePointerUp);
    window.addEventListener("pointercancel", onComparePointerUp);
  });
  compareLine.addEventListener("touchstart", (e) => {
    if (e.touches.length !== 1) return;
    e.preventDefault();
    e.stopPropagation();
    compareTouchId = e.touches[0].identifier;
    compareLine.classList.add("dragging");
    setCompareFromClientX(e.touches[0].clientX);
  }, { passive: false });
  compareLine.addEventListener("touchmove", (e) => {
    if (compareTouchId === null) return;
    const t = [...e.touches].find((x) => x.identifier === compareTouchId);
    if (!t) return;
    e.preventDefault();
    e.stopPropagation();
    setCompareFromClientX(t.clientX);
  }, { passive: false });
  compareLine.addEventListener("touchend", (e) => {
    if (compareTouchId === null) return;
    const t = [...e.changedTouches].find((x) => x.identifier === compareTouchId);
    if (!t) return;
    e.preventDefault();
    e.stopPropagation();
    compareTouchId = null;
    compareLine.classList.remove("dragging");
  }, { passive: false });
  compareLine.addEventListener("touchcancel", () => {
    compareTouchId = null;
    compareLine.classList.remove("dragging");
  });

  // Native touch events (passive: false) guarantee iOS Safari never steals finger area drags
  canvasBox.addEventListener("touchstart", (e) => {
    if (e.target && e.target.closest(".pin, .rect-badge, .rect-del, .rect-drag, #compare-line")) return;
    if (e.touches.length !== 1) return;
    const t = e.touches[0];
    if (startCanvasGesture(t.clientX, t.clientY)) {
      activeTouchId = t.identifier;
      e.preventDefault();
    }
  }, { passive: false });

  canvasBox.addEventListener("touchmove", (e) => {
    if (activeTouchId === null) return;
    const t = [...e.touches].find((x) => x.identifier === activeTouchId);
    if (!t) return;
    e.preventDefault();
    moveCanvasGesture(t.clientX, t.clientY);
  }, { passive: false });

  canvasBox.addEventListener("touchend", (e) => {
    if (activeTouchId === null) return;
    const t = [...e.changedTouches].find((x) => x.identifier === activeTouchId);
    activeTouchId = null;
    if (!t) return;
    e.preventDefault();
    endCanvasGesture(t.clientX, t.clientY);
  }, { passive: false });

  canvasBox.addEventListener("touchcancel", () => {
    activeTouchId = null;
    dragStart = null;
  });

  // Pointer events for mouse / stylus / non-touch environments
  function onWinPointerMove(e) {
    if (e.pointerType === "touch") return;
    moveCanvasGesture(e.clientX, e.clientY);
  }
  function onWinPointerUp(e) {
    if (e.pointerType === "touch") return;
    window.removeEventListener("pointermove", onWinPointerMove);
    window.removeEventListener("pointerup", onWinPointerUp);
    window.removeEventListener("pointercancel", onWinPointerCancel);
    endCanvasGesture(e.clientX, e.clientY);
  }
  function onWinPointerCancel() {
    window.removeEventListener("pointermove", onWinPointerMove);
    window.removeEventListener("pointerup", onWinPointerUp);
    window.removeEventListener("pointercancel", onWinPointerCancel);
    dragStart = null;
  }
  canvasBox.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "touch") return;
    if (e.target && e.target.closest(".pin, .rect-badge, .rect-del, .rect-drag, #compare-line")) return;
    if (e.pointerType === "mouse" && e.button !== 0) return;
    if (!startCanvasGesture(e.clientX, e.clientY)) return;
    e.preventDefault();
    window.addEventListener("pointermove", onWinPointerMove);
    window.addEventListener("pointerup", onWinPointerUp);
    window.addEventListener("pointercancel", onWinPointerCancel);
  });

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
    el("comment-note").blur();
    clearPendingSelection();
    persist(); renderComments(); renderModalPins(); renderDeviceSidebar(); renderFilters(); renderGallery();
    if (isMobile()) {
      applyMobileSheetState("collapsed");
      toast("Comment added");
    }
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
      '<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,viewport-fit=cover" />',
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

  function syncHeaderHeight() {
    const hdr = document.querySelector("header");
    if (!hdr) return;
    document.documentElement.style.setProperty("--header-h", `${Math.ceil(hdr.getBoundingClientRect().height)}px`);
  }
  syncHeaderHeight();
  if (typeof ResizeObserver !== "undefined") {
    const hdr = document.querySelector("header");
    if (hdr) new ResizeObserver(syncHeaderHeight).observe(hdr);
  }
  window.addEventListener("resize", syncHeaderHeight);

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
