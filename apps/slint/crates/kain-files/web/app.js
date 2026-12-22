(function () {
  "use strict";

  const boot = window.__KAIN_BOOT__ || {};
  const state = {
    currentPath: boot.initialPath || "/",
    category: "all",
    nav: boot.initialTab || "files",
    sort: "name",
    order: "asc",
    gridMode: false,
    entries: [],
    selectedPaths: new Set(),
    activeIndex: -1,
    activeView: null,
    searchMode: false,
    notes: [],
    activeNote: null,
  };

  const el = (id) => document.getElementById(id);

  function fmtSize(bytes, isDir) {
    if (isDir) return "DIR";
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return Math.round(bytes / 1024) + " KB";
    return (bytes / (1024 * 1024)).toFixed(1) + " MB";
  }

  function showToast(msg, isError = false) {
    const t = el("toast");
    t.textContent = msg;
    t.classList.remove("hidden", "error");
    if (isError) t.classList.add("error");
    clearTimeout(state._toastTimer);
    state._toastTimer = setTimeout(() => t.classList.add("hidden"), 3500);
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    const text = await res.text();
    let data = {};
    try {
      data = JSON.parse(text);
    } catch {
      data = { ok: res.ok, message: text };
    }
    if (!res.ok && data.ok !== false) {
      throw new Error(data.message || `HTTP ${res.status}`);
    }
    return data;
  }

  function setTheme(dark) {
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
    state.darkMode = dark;
  }

  function openDrawer(open) {
    el("sidebar").classList.toggle("open", open);
    el("drawer-backdrop").classList.toggle("hidden", !open);
  }

  function switchNav(nav, cat = "all") {
    state.nav = nav;
    state.category = cat;
    document.querySelectorAll(".nav-item").forEach((b) => {
      const match =
        b.dataset.nav === nav &&
        (nav !== "files" || (b.dataset.cat || "all") === cat);
      b.classList.toggle("active", match);
    });
    ["files", "notes", "safe", "trash", "storage", "share"].forEach((v) => {
      el("view-" + v).classList.toggle("hidden", v !== nav);
    });
    openDrawer(false);

    if (nav === "files") {
      state.searchMode = false;
      loadDir(cat !== "all" ? "/" : state.currentPath);
    } else if (nav === "notes") {
      loadNotes();
    } else if (nav === "safe") {
      refreshSafe();
    } else if (nav === "trash") {
      loadTrash();
    } else if (nav === "storage") {
      loadStorage();
    }
  }

  async function loadHealthAndMounts() {
    try {
      const h = await api("/api/v1/health");
      el("health-badge").textContent = `${h.index_count} indexed (${h.index_ms} ms)`;
    } catch {
      el("health-badge").textContent = "Ready";
    }
    try {
      const m = await api("/api/v1/mounts");
      const box = el("mounts-list");
      box.innerHTML = "";
      (m.mounts || []).slice(0, 5).forEach((mt) => {
        const div = document.createElement("div");
        div.className = "mount-chip";
        div.textContent = `${mt.mountpoint} (${mt.fstype})`;
        box.appendChild(div);
      });
    } catch {}
  }

  async function loadDir(path) {
    state.currentPath = path || "/";
    state.searchMode = false;
    el("btn-clear-search").classList.add("hidden");
    try {
      const qs = new URLSearchParams({
        path: state.currentPath,
        offset: "0",
        limit: "2000",
        sort: state.sort,
        order: state.order,
        category: state.category,
      });
      const res = await api("/api/v1/list?" + qs.toString());
      if (!res.ok) {
        showToast(res.message || "Failed to load directory", true);
        return;
      }
      state.entries = res.entries || [];
      state.activeIndex = -1;
      el("storage-pill").textContent = res.storage?.label || "Local";
      el("list-summary").textContent = `${res.total} items`;
      renderBreadcrumbs(res.breadcrumbs || []);
      renderVirtual();
    } catch (e) {
      showToast(e.message, true);
    }
  }

  function renderBreadcrumbs(crumbs) {
    const box = el("breadcrumbs");
    box.innerHTML = "";
    crumbs.forEach((c) => {
      const btn = document.createElement("button");
      btn.className = "crumb-btn";
      btn.textContent = c.name;
      btn.onclick = () => {
        state.category = "all";
        loadDir(c.path);
      };
      box.appendChild(btn);
    });
  }

  async function runSearch(q) {
    const query = q.trim();
    if (!query) {
      el("search-meta").textContent = "";
      el("btn-clear-search").classList.add("hidden");
      if (state.searchMode) loadDir(state.currentPath);
      return;
    }
    state.searchMode = true;
    el("btn-clear-search").classList.remove("hidden");
    try {
      const res = await api(`/api/v1/search?q=${encodeURIComponent(query)}&limit=150`);
      state.entries = (res.hits || []).map((h) => ({
        path: h.path,
        rel_path: h.rel_path,
        name: h.name,
        is_dir: h.is_dir,
        size: h.size,
        mtime_ms: h.mtime_ms,
        ext: (h.name.split(".").pop() || "").toLowerCase(),
        category: h.category,
      }));
      el("search-meta").textContent = `${state.entries.length} hits (${res.elapsed_ms} ms)`;
      el("list-summary").textContent = `Search: "${query}" (${state.entries.length})`;
      renderVirtual();
    } catch (e) {
      showToast(e.message, true);
    }
  }

  function rowHeight() {
    return window.innerWidth < 1200 ? 52 : 44;
  }

  function renderVirtual() {
    const scroller = el("virtual-scroll");
    const spacer = el("virtual-spacer");
    const container = el("virtual-items");
    const items = state.entries;

    container.classList.toggle("grid-mode", state.gridMode);
    if (state.gridMode) {
      spacer.style.height = "0px";
      container.style.transform = "translateY(0px)";
      container.innerHTML = "";
      items.slice(0, 240).forEach((ent, idx) => {
        const card = document.createElement("div");
        card.className = "grid-card" + (state.selectedPaths.has(ent.path) ? " selected" : "");
        card.tabIndex = 0;
        if (!ent.is_dir && ent.category === "images") {
          const img = document.createElement("img");
          img.className = "grid-thumb";
          img.loading = "lazy";
          img.alt = ent.name;
          img.src = `/api/v1/thumb?path=${encodeURIComponent(ent.path)}&size=180`;
          card.appendChild(img);
        } else {
          const ic = document.createElement("div");
          ic.className = "grid-icon";
          ic.textContent = ent.is_dir ? "📁" : "📄";
          card.appendChild(ic);
        }
        const nm = document.createElement("div");
        nm.className = "row-name";
        nm.textContent = ent.name;
        card.appendChild(nm);
        card.onclick = () => onEntryActivate(ent, idx);
        container.appendChild(card);
      });
      return;
    }

    const rh = rowHeight();
    const totalH = items.length * rh;
    spacer.style.height = totalH + "px";

    const viewH = scroller.clientHeight || 500;
    const scrollTop = scroller.scrollTop || 0;
    const start = Math.max(0, Math.floor(scrollTop / rh) - 6);
    const visibleCount = Math.ceil(viewH / rh) + 14;
    const end = Math.min(items.length, start + visibleCount);

    container.style.transform = `translateY(${start * rh}px)`;
    container.innerHTML = "";

    for (let i = start; i < end; i++) {
      const ent = items[i];
      const row = document.createElement("div");
      row.className =
        "file-row" +
        (state.selectedPaths.has(ent.path) || i === state.activeIndex ? " selected" : "");
      row.setAttribute("role", "option");
      row.dataset.index = String(i);
      row.tabIndex = 0;

      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.className = "row-check";
      cb.checked = state.selectedPaths.has(ent.path);
      cb.setAttribute("aria-label", "Select " + ent.name);
      cb.onclick = (ev) => {
        ev.stopPropagation();
        toggleSelect(ent.path);
      };

      const badge = document.createElement("span");
      badge.className = "kind-badge" + (ent.is_dir ? " dir" : "");
      badge.textContent = ent.is_dir ? "DIR" : (ent.ext || "FILE").toUpperCase().slice(0, 5);

      const nm = document.createElement("span");
      nm.className = "row-name";
      nm.textContent = ent.name;
      nm.title = ent.name;

      const sz = document.createElement("span");
      sz.className = "row-size";
      sz.textContent = fmtSize(ent.size, ent.is_dir);

      row.appendChild(cb);
      row.appendChild(badge);
      row.appendChild(nm);
      row.appendChild(sz);

      row.onclick = () => onEntryActivate(ent, i);
      container.appendChild(row);
    }
  }

  function toggleSelect(path) {
    if (state.selectedPaths.has(path)) {
      state.selectedPaths.delete(path);
    } else {
      if (boot.chooser && !boot.chooserMultiple) {
        state.selectedPaths.clear();
      }
      state.selectedPaths.add(path);
    }
    updateChooserCount();
    renderVirtual();
  }

  function updateChooserCount() {
    el("chooser-count").textContent = `${state.selectedPaths.size} selected`;
  }

  function onEntryActivate(ent, idx) {
    state.activeIndex = idx;
    if (ent.is_dir) {
      state.category = "all";
      loadDir(ent.rel_path || ent.path);
      return;
    }
    if (boot.chooser) {
      if (!boot.chooserMultiple) {
        state.selectedPaths.clear();
      }
      state.selectedPaths.add(ent.path);
      updateChooserCount();
    }
    openPreview(ent.path, 0);
    renderVirtual();
  }

  async function openPreview(path, offset = 0) {
    const pane = el("preview-pane");
    pane.classList.remove("empty");
    pane.classList.add("active-mobile");
    el("preview-empty").classList.add("hidden");
    el("preview-body").classList.remove("hidden");
    el("pv-checksum-out").textContent = "";

    try {
      const vp = await api(
        `/api/v1/view?path=${encodeURIComponent(path)}&offset=${offset}&chunk_bytes=131072`
      );
      state.activeView = vp;
      el("pv-title").textContent = vp.name || "File";
      el("pv-meta").textContent = `${vp.mime || ""} · ${fmtSize(vp.size || 0, false)}`;

      const banner = el("pv-banner");
      if (vp.fidelity_banner) {
        banner.textContent = vp.fidelity_banner;
        banner.classList.remove("hidden");
      } else {
        banner.classList.add("hidden");
      }

      const content = el("pv-content");
      content.innerHTML = "";

      if (!vp.ok) {
        const errBox = document.createElement("div");
        errBox.className = "error-card";
        errBox.innerHTML = `<strong>${vp.error_code || "CORRUPT_OR_UNSUPPORTED"}</strong><p>${
          vp.message || "File could not be parsed safely."
        }</p>`;
        content.appendChild(errBox);
        return;
      }

      if (vp.kind === "text" || vp.kind === "markdown" || vp.kind === "font") {
        const tv = vp.text;
        if (vp.kind === "markdown" && tv.rendered_html) {
          const mdDiv = document.createElement("div");
          mdDiv.className = "md-preview";
          mdDiv.innerHTML = tv.rendered_html;
          content.appendChild(mdDiv);
        }
        const ta = document.createElement("textarea");
        ta.id = "pv-text-editor";
        ta.className = "code-editor";
        ta.value = tv.content || "";
        ta.readOnly = !vp.editable;
        content.appendChild(ta);

        const bar = document.createElement("div");
        bar.className = "inline-form";
        if (vp.editable) {
          const saveBtn = document.createElement("button");
          saveBtn.className = "btn btn-primary touch-target";
          saveBtn.textContent = "Save Atomic";
          saveBtn.onclick = async () => {
            const res = await api("/api/v1/save", {
              method: "POST",
              body: JSON.stringify({ path: vp.path, content: ta.value }),
            });
            if (res.ok) showToast("Saved atomically");
          };
          bar.appendChild(saveBtn);
        }
        if (tv.has_more) {
          const nextBtn = document.createElement("button");
          nextBtn.className = "btn btn-ghost touch-target";
          nextBtn.textContent = `Next Chunk (offset ${tv.byte_offset + tv.chunk_bytes})`;
          nextBtn.onclick = () => openPreview(vp.path, tv.byte_offset + tv.chunk_bytes);
          bar.appendChild(nextBtn);
        }
        content.appendChild(bar);
      } else if (vp.kind === "csv" && vp.csv) {
        const cv = vp.csv;
        const wrap = document.createElement("div");
        wrap.className = "table-scroll";
        const tbl = document.createElement("table");
        tbl.className = "data-table";
        const thead = document.createElement("thead");
        const htr = document.createElement("tr");
        (cv.headers || []).forEach((h) => {
          const th = document.createElement("th");
          th.textContent = h;
          htr.appendChild(th);
        });
        thead.appendChild(htr);
        tbl.appendChild(thead);
        const tbody = document.createElement("tbody");
        (cv.rows || []).forEach((r) => {
          const tr = document.createElement("tr");
          r.forEach((c) => {
            const td = document.createElement("td");
            td.textContent = c;
            tr.appendChild(td);
          });
          tbody.appendChild(tr);
        });
        tbl.appendChild(tbody);
        wrap.appendChild(tbl);
        content.appendChild(wrap);

        if (cv.has_more) {
          const nextBtn = document.createElement("button");
          nextBtn.className = "btn btn-ghost touch-target";
          nextBtn.textContent = "Load Next 256 KB Chunk";
          nextBtn.onclick = () => openPreview(vp.path, cv.chunk_offset + 131072);
          content.appendChild(nextBtn);
        }
      } else if (vp.kind === "docx" && vp.docx) {
        const box = document.createElement("div");
        box.className = "md-preview";
        vp.docx.paragraphs.forEach((p) => {
          const pEl = document.createElement(p.style.startsWith("Heading") ? "h3" : "p");
          pEl.textContent = p.text;
          box.appendChild(pEl);
        });
        content.appendChild(box);
        const ta = document.createElement("textarea");
        ta.className = "code-editor";
        ta.value = vp.docx.raw_text || "";
        content.appendChild(ta);
        const saveBtn = document.createElement("button");
        saveBtn.className = "btn btn-primary touch-target";
        saveBtn.textContent = "Save DOCX v1";
        saveBtn.onclick = async () => {
          const r = await api("/api/v1/docx/save", {
            method: "POST",
            body: JSON.stringify({ path: vp.path, body_text: ta.value }),
          });
          if (r.ok) showToast("DOCX saved atomically");
        };
        content.appendChild(saveBtn);
      } else if (vp.kind === "xlsx" && vp.xlsx) {
        const sheet = vp.xlsx.sheets[0];
        const wrap = document.createElement("div");
        wrap.className = "table-scroll";
        const tbl = document.createElement("table");
        tbl.className = "data-table";
        const editableRows = sheet.rows.map((r) => [...r]);
        sheet.rows.forEach((r, ri) => {
          const tr = document.createElement("tr");
          r.forEach((c, ci) => {
            const td = document.createElement("td");
            td.contentEditable = vp.editable ? "true" : "false";
            td.textContent = c;
            td.oninput = () => {
              editableRows[ri][ci] = td.textContent || "";
            };
            tr.appendChild(td);
          });
          tbl.appendChild(tr);
        });
        wrap.appendChild(tbl);
        content.appendChild(wrap);
        if (vp.editable) {
          const saveBtn = document.createElement("button");
          saveBtn.className = "btn btn-primary touch-target";
          saveBtn.textContent = "Save XLSX v1";
          saveBtn.onclick = async () => {
            const r = await api("/api/v1/xlsx/save", {
              method: "POST",
              body: JSON.stringify({
                path: vp.path,
                sheet_name: sheet.name,
                rows: editableRows,
              }),
            });
            if (r.ok) showToast("XLSX saved atomically");
          };
          content.appendChild(saveBtn);
        }
      } else if (vp.kind === "pptx" && vp.pptx) {
        vp.pptx.slides.forEach((sl) => {
          const card = document.createElement("div");
          card.className = "card-box";
          card.innerHTML = `<strong>Slide ${sl.index}: ${escapeHtml(sl.title)}</strong>`;
          const ul = document.createElement("ul");
          sl.body.forEach((b) => {
            const li = document.createElement("li");
            li.textContent = b;
            ul.appendChild(li);
          });
          card.appendChild(ul);
          if (sl.notes) {
            const np = document.createElement("p");
            np.className = "muted";
            np.textContent = "Notes: " + sl.notes;
            card.appendChild(np);
          }
          content.appendChild(card);
        });
      } else if (vp.kind === "epub" && vp.epub) {
        const h = document.createElement("h3");
        h.textContent = vp.epub.title;
        content.appendChild(h);
        vp.epub.chapters.forEach((ch) => {
          const card = document.createElement("div");
          card.className = "md-preview";
          card.innerHTML = `<h4>${escapeHtml(ch.title)}</h4>` + ch.html;
          content.appendChild(card);
        });
      } else if (vp.kind === "pdf" && vp.pdf) {
        const pv = vp.pdf;
        const info = document.createElement("div");
        info.className = "card-box";
        info.textContent = `Pages: ${pv.page_count} · Tools: ${
          (pv.tools_available || []).join(", ") || "built-in preview"
        }`;
        content.appendChild(info);

        const embed = document.createElement("iframe");
        embed.className = "pv-pdf-frame";
        embed.title = vp.name;
        embed.src = pv.stream_url;
        content.appendChild(embed);

        const pre = document.createElement("pre");
        pre.className = "code-box";
        pre.textContent = pv.text_preview;
        content.appendChild(pre);
      } else if (vp.kind === "image" && vp.image) {
        const iv = vp.image;
        const img = document.createElement("img");
        img.className = "pv-image";
        img.src = iv.stream_url;
        img.alt = vp.name;
        content.appendChild(img);

        const bar = document.createElement("div");
        bar.className = "inline-form";
        const rotBtn = document.createElement("button");
        rotBtn.className = "btn btn-ghost touch-target";
        rotBtn.textContent = "Rotate 90° & Scrub EXIF Export";
        rotBtn.onclick = async () => {
          const r = await api("/api/v1/image/edit", {
            method: "POST",
            body: JSON.stringify({ path: vp.path, rotate_deg: 90, scrub_exif: true }),
          });
          if (r.ok) {
            showToast("Exported clean image: " + r.out_path);
            loadDir(state.currentPath);
          }
        };
        bar.appendChild(rotBtn);
        content.appendChild(bar);

        if (iv.exif && (iv.exif.make || iv.exif.model || iv.exif.raw_tags?.length)) {
          const exBox = document.createElement("div");
          exBox.className = "card-box";
          exBox.innerHTML = `<strong>EXIF Metadata</strong>
            <div>Make: ${escapeHtml(iv.exif.make || "—")} · Model: ${escapeHtml(iv.exif.model || "—")}</div>
            <div>Date: ${escapeHtml(iv.exif.datetime || "—")} · GPS: ${escapeHtml(iv.exif.gps_lat || "—")}, ${escapeHtml(iv.exif.gps_lon || "—")}</div>`;
          content.appendChild(exBox);
        }
      } else if ((vp.kind === "audio" || vp.kind === "video") && vp.media) {
        const mv = vp.media;
        const player = document.createElement(vp.kind === "video" ? "video" : "audio");
        player.className = "pv-media";
        player.controls = true;
        player.src = mv.stream_url;
        content.appendChild(player);
        const info = document.createElement("div");
        info.className = "card-box";
        info.textContent = `Codec: ${mv.codec || mv.format}${
          mv.duration_sec ? " · " + mv.duration_sec.toFixed(2) + "s" : ""
        }`;
        content.appendChild(info);
      } else if (vp.kind === "archive" && vp.archive) {
        const bar = document.createElement("div");
        bar.className = "inline-form";
        const exBtn = document.createElement("button");
        exBtn.className = "btn btn-primary touch-target";
        exBtn.textContent = "Extract Safely (Zip-Slip Guard)";
        exBtn.onclick = async () => {
          const dest = (state.currentPath === "/" ? "" : state.currentPath + "/") + "extracted_" + vp.name.replace(/\.zip$/i, "");
          const r = await api("/api/v1/archive/extract", {
            method: "POST",
            body: JSON.stringify({ path: vp.path, dest }),
          });
          if (r.ok) {
            showToast(`Extracted ${(r.extracted || []).length} files`);
            loadDir(state.currentPath);
          } else {
            showToast(r.message || "Extract blocked", true);
          }
        };
        bar.appendChild(exBtn);
        content.appendChild(bar);

        const wrap = document.createElement("div");
        wrap.className = "table-scroll";
        const tbl = document.createElement("table");
        tbl.className = "data-table";
        tbl.innerHTML = "<thead><tr><th>Entry</th><th>Size</th></tr></thead>";
        const tb = document.createElement("tbody");
        vp.archive.entries.forEach((ae) => {
          const tr = document.createElement("tr");
          tr.innerHTML = `<td>${escapeHtml(ae.name)}</td><td>${fmtSize(ae.size, ae.is_dir)}</td>`;
          tb.appendChild(tr);
        });
        tbl.appendChild(tb);
        wrap.appendChild(tbl);
        content.appendChild(wrap);
      }
    } catch (e) {
      showToast(e.message, true);
    }
  }

  function escapeHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  async function loadNotes() {
    try {
      const res = await api("/api/v1/notes");
      state.notes = res.notes || [];
      const list = el("notes-list");
      list.innerHTML = "";
      state.notes.forEach((n) => {
        const b = document.createElement("button");
        b.className = "nav-item" + (state.activeNote?.name === n.name ? " active" : "");
        b.textContent = n.title || n.name;
        b.onclick = () => selectNote(n);
        list.appendChild(b);
      });
      if (!state.activeNote && state.notes.length > 0) {
        selectNote(state.notes[0]);
      }
    } catch (e) {
      showToast(e.message, true);
    }
  }

  function selectNote(n) {
    state.activeNote = n;
    el("note-name-input").value = n.name;
    el("note-editor").value = n.content;
    el("note-preview").innerHTML = n.rendered_html || "";
  }

  async function refreshSafe() {
    try {
      const res = await api("/api/v1/safe/list");
      if (res.ok) {
        showSafeUnlocked(res.entries || []);
        return;
      }
    } catch {}
    el("safe-locked-card").classList.remove("hidden");
    el("safe-unlocked-card").classList.add("hidden");
    el("btn-safe-lock").classList.add("hidden");
  }

  function showSafeUnlocked(entries) {
    el("safe-locked-card").classList.add("hidden");
    el("safe-unlocked-card").classList.remove("hidden");
    el("btn-safe-lock").classList.remove("hidden");
    const box = el("safe-entries-list");
    box.innerHTML = "";
    entries.forEach((ent) => {
      const card = document.createElement("div");
      card.className = "card-box";
      card.innerHTML = `<strong>${escapeHtml(ent.name)}</strong><div class="muted">${fmtSize(ent.size, false)}</div>`;
      const btn = document.createElement("button");
      btn.className = "btn btn-xs touch-target";
      btn.textContent = "Decrypt & View";
      btn.onclick = async () => {
        const r = await api(`/api/v1/safe/open?id=${encodeURIComponent(ent.id)}`);
        if (r.ok) {
          const pre = el("safe-opened-view");
          pre.textContent = r.text || "";
          pre.classList.remove("hidden");
        }
      };
      card.appendChild(btn);
      box.appendChild(card);
    });
  }

  async function loadTrash() {
    const res = await api("/api/v1/trash");
    const box = el("trash-list");
    box.innerHTML = "";
    (res.items || []).forEach((it) => {
      const card = document.createElement("div");
      card.className = "card-box";
      card.innerHTML = `<strong>${escapeHtml(it.name)}</strong>
        <div class="muted">From: ${escapeHtml(it.original_path)} · Expires: ${escapeHtml(it.expires_at)}</div>`;
      const btn = document.createElement("button");
      btn.className = "btn btn-primary btn-xs touch-target";
      btn.textContent = "Restore";
      btn.onclick = async () => {
        const r = await api("/api/v1/trash/restore", {
          method: "POST",
          body: JSON.stringify({ id: it.id }),
        });
        if (r.ok) {
          showToast("Restored " + it.name);
          loadTrash();
        }
      };
      card.appendChild(btn);
      box.appendChild(card);
    });
    if (!(res.items || []).length) {
      box.innerHTML = `<div class="card-box muted">Trash is empty.</div>`;
    }
  }

  async function loadStorage() {
    const res = await api("/api/v1/storage/analyze");
    const a = res.analysis;
    const box = el("storage-content");
    box.innerHTML = "";
    const sum = document.createElement("div");
    sum.className = "card-box";
    sum.innerHTML = `<strong>${escapeHtml(a.storage.label)}</strong>
      <div class="muted">Scanned ${a.scanned_files} files (${fmtSize(a.scanned_bytes, false)}) · Junk: ${a.junk_files.length} files (${fmtSize(a.junk_bytes, false)}) · Duplicate groups: ${a.duplicates.length}</div>`;
    box.appendChild(sum);

    const cats = document.createElement("div");
    cats.className = "card-box";
    cats.innerHTML = "<strong>By Category</strong>";
    a.categories.forEach((c) => {
      const row = document.createElement("div");
      row.textContent = `${c.category}: ${c.count} files (${fmtSize(c.bytes, false)})`;
      cats.appendChild(row);
    });
    box.appendChild(cats);
  }

  function showModal(title, desc, fields, onOk) {
    el("modal-title").textContent = title;
    el("modal-desc").textContent = desc;
    const fbox = el("modal-fields");
    fbox.innerHTML = "";
    const inputs = {};
    fields.forEach((f) => {
      const inp = document.createElement("input");
      inp.className = "text-input";
      inp.type = f.type || "text";
      inp.placeholder = f.placeholder || "";
      inp.value = f.value || "";
      inp.setAttribute("aria-label", f.label || f.key);
      fbox.appendChild(inp);
      inputs[f.key] = inp;
    });
    el("modal-overlay").classList.remove("hidden");
    const first = Object.values(inputs)[0];
    if (first) first.focus();

    el("modal-cancel").onclick = () => el("modal-overlay").classList.add("hidden");
    el("modal-ok").onclick = async () => {
      const vals = {};
      for (const k of Object.keys(inputs)) vals[k] = inputs[k].value;
      el("modal-overlay").classList.add("hidden");
      await onOk(vals);
    };
  }

  function bindEvents() {
    el("btn-drawer").onclick = () => openDrawer(true);
    el("btn-close-drawer").onclick = () => openDrawer(false);
    el("drawer-backdrop").onclick = () => openDrawer(false);
    el("btn-theme").onclick = () => setTheme(!state.darkMode);

    document.querySelectorAll(".nav-item").forEach((b) => {
      b.onclick = () => switchNav(b.dataset.nav, b.dataset.cat || "all");
    });

    el("btn-up").onclick = () => {
      if (state.currentPath === "/" || !state.currentPath) return;
      const parts = state.currentPath.replace(/\/+$/, "").split("/").filter(Boolean);
      parts.pop();
      loadDir(parts.length ? parts.join("/") : "/");
    };

    el("virtual-scroll").addEventListener("scroll", () => renderVirtual());
    window.addEventListener("resize", () => renderVirtual());

    let searchTimer = null;
    el("search-input").addEventListener("input", (ev) => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => runSearch(ev.target.value), 80);
    });
    el("btn-clear-search").onclick = () => {
      el("search-input").value = "";
      el("search-meta").textContent = "";
      loadDir(state.currentPath);
    };

    el("sort-select").onchange = (ev) => {
      state.sort = ev.target.value;
      loadDir(state.currentPath);
    };

    el("btn-view-mode").onclick = () => {
      state.gridMode = !state.gridMode;
      el("btn-view-mode").textContent = state.gridMode ? "List" : "Grid";
      renderVirtual();
    };

    el("btn-mkdir").onclick = () => {
      showModal("New Folder", "Create directory inside current folder", [
        { key: "name", label: "Folder name", placeholder: "new_folder" },
      ], async (v) => {
        if (!v.name) return;
        const p = (state.currentPath === "/" ? "" : state.currentPath + "/") + v.name;
        const r = await api("/api/v1/mkdir", { method: "POST", body: JSON.stringify({ path: p }) });
        if (r.ok) { showToast("Folder created"); loadDir(state.currentPath); }
        else showToast(r.message || "Error", true);
      });
    };

    el("btn-newfile").onclick = () => {
      showModal("New File", "Create UTF-8 text/Markdown file atomically", [
        { key: "name", label: "Filename", placeholder: "notes.txt" },
        { key: "content", label: "Content", placeholder: "Initial text" },
      ], async (v) => {
        if (!v.name) return;
        const p = (state.currentPath === "/" ? "" : state.currentPath + "/") + v.name;
        const r = await api("/api/v1/save", { method: "POST", body: JSON.stringify({ path: p, content: v.content || "" }) });
        if (r.ok) { showToast("File created"); loadDir(state.currentPath); }
        else showToast(r.message || "Error", true);
      });
    };

    el("btn-batch-rename").onclick = () => {
      const paths = Array.from(state.selectedPaths);
      if (!paths.length) { showToast("Select files first using checkboxes", true); return; }
      showModal("Batch Rename", `Rename ${paths.length} selected items`, [
        { key: "prefix", label: "Prefix", placeholder: "prefix_" },
        { key: "suffix", label: "Suffix", placeholder: "_v2" },
      ], async (v) => {
        const r = await api("/api/v1/batch-rename", {
          method: "POST",
          body: JSON.stringify({ paths, prefix: v.prefix || "", suffix: v.suffix || "" }),
        });
        if (r.ok) {
          state.selectedPaths.clear();
          showToast(`Renamed ${(r.renamed || []).length} items`);
          loadDir(state.currentPath);
        }
      });
    };

    el("btn-undo").onclick = async () => {
      const r = await api("/api/v1/undo", { method: "POST" });
      if (r.ok) {
        showToast("Undid: " + (r.summary || r.op));
        loadDir(state.currentPath);
      } else {
        showToast(r.message || "Nothing to undo", true);
      }
    };

    el("pv-btn-close").onclick = () => {
      const pane = el("preview-pane");
      pane.classList.remove("active-mobile");
      pane.classList.add("empty");
      el("preview-body").classList.add("hidden");
      el("preview-empty").classList.remove("hidden");
    };

    el("pv-btn-rename").onclick = () => {
      if (!state.activeView) return;
      const vp = state.activeView;
      showModal("Rename", vp.name, [{ key: "to", label: "New name", value: vp.name }], async (v) => {
        if (!v.to) return;
        const r = await api("/api/v1/rename", { method: "POST", body: JSON.stringify({ from: vp.path, to: v.to }) });
        if (r.ok) {
          showToast("Renamed to " + r.entry.name);
          loadDir(state.currentPath);
          openPreview(r.entry.path);
        } else showToast(r.message || "Rename failed", true);
      });
    };

    el("pv-btn-trash").onclick = async () => {
      if (!state.activeView) return;
      const r = await api("/api/v1/delete", {
        method: "POST",
        body: JSON.stringify({ path: state.activeView.path, permanent: false }),
      });
      if (r.ok) {
        showToast("Moved to Trash");
        el("pv-btn-close").click();
        loadDir(state.currentPath);
      }
    };

    el("pv-btn-checksum").onclick = async () => {
      if (!state.activeView) return;
      const r = await api(`/api/v1/checksum?path=${encodeURIComponent(state.activeView.path)}`);
      if (r.ok) {
        el("pv-checksum-out").textContent = `SHA256: ${r.checksum.sha256.slice(0, 16)}… | BLAKE3: ${r.checksum.blake3.slice(0, 16)}…`;
      }
    };

    // Notes
    el("btn-note-new").onclick = () => {
      state.activeNote = null;
      el("note-name-input").value = "untitled_note.md";
      el("note-editor").value = "# New Note\n\n";
      el("note-preview").innerHTML = "<h1>New Note</h1>";
    };
    el("btn-note-save").onclick = async () => {
      const name = el("note-name-input").value.trim() || "untitled_note.md";
      const content = el("note-editor").value;
      const r = await api("/api/v1/notes/save", { method: "POST", body: JSON.stringify({ name, content }) });
      if (r.ok) {
        showToast("Note saved");
        selectNote(r.note);
        loadNotes();
      }
    };

    // Safe
    el("btn-safe-unlock").onclick = async () => {
      const pass = el("safe-pass-input").value;
      const r = await api("/api/v1/safe/unlock", { method: "POST", body: JSON.stringify({ passphrase: pass }) });
      if (r.ok) {
        showToast("Safe unlocked");
        showSafeUnlocked(r.entries || []);
      } else showToast(r.message || "Unlock failed", true);
    };
    el("btn-safe-lock").onclick = async () => {
      await api("/api/v1/safe/lock", { method: "POST" });
      refreshSafe();
      showToast("Safe locked");
    };
    el("btn-safe-seal").onclick = async () => {
      const name = el("safe-seal-name").value.trim() || "secret.txt";
      const content = el("safe-seal-text").value;
      const r = await api("/api/v1/safe/seal", { method: "POST", body: JSON.stringify({ name, content }) });
      if (r.ok) {
        el("safe-seal-text").value = "";
        showToast("Sealed with ChaCha20-Poly1305");
        refreshSafe();
      }
    };

    // Trash & Storage & Share
    el("btn-trash-empty").onclick = async () => {
      const r = await api("/api/v1/trash/empty", { method: "POST" });
      if (r.ok) { showToast(`Emptied ${r.removed} items`); loadTrash(); }
    };
    el("btn-storage-refresh").onclick = () => loadStorage();
    el("btn-storage-clean").onclick = async () => {
      const r = await api("/api/v1/storage/clean", { method: "POST", body: JSON.stringify({ remove_junk: true }) });
      if (r.ok) { showToast(`Removed ${r.removed} junk files`); loadStorage(); }
    };
    el("btn-share-start").onclick = async () => {
      const r = await api("/api/v1/share/start", { method: "POST" });
      if (r.ok) {
        const s = r.session;
        el("share-status-card").innerHTML = `<strong>Receiver Listening</strong><div class="mono-sm">Session: ${s.session_id} · Port: ${s.port} · X25519 PubKey: ${s.public_key_hex}</div>`;
        el("share-port").value = String(s.port);
        el("share-pubkey").value = s.public_key_hex;
      }
    };
    el("btn-share-send").onclick = async () => {
      const r = await api("/api/v1/share/send", {
        method: "POST",
        body: JSON.stringify({
          host: el("share-host").value,
          port: Number(el("share-port").value),
          peer_pub_hex: el("share-pubkey").value,
          path: el("share-filepath").value,
        }),
      });
      if (r.ok) showToast("Encrypted transfer complete: " + r.sent_name);
      else showToast(r.message || "Share failed", true);
    };

    // Chooser
    if (boot.chooser) {
      el("chooser-banner").classList.remove("hidden");
      el("chooser-title").textContent = boot.chooserTitle || "Choose File";
      el("btn-chooser-ok").onclick = async () => {
        const sel = Array.from(state.selectedPaths);
        await api("/api/v1/chooser/complete", { method: "POST", body: JSON.stringify({ selected: sel, cancelled: false }) });
        window.webkit?.messageHandlers?.kainHost?.postMessage("CHOOSE_OK:" + sel.join("\n"));
      };
      el("btn-chooser-cancel").onclick = async () => {
        await api("/api/v1/chooser/complete", { method: "POST", body: JSON.stringify({ selected: [], cancelled: true }) });
        window.webkit?.messageHandlers?.kainHost?.postMessage("CHOOSE_CANCEL");
      };
    }

    // Keyboard shortcuts
    document.addEventListener("keydown", (ev) => {
      const tag = document.activeElement?.tagName;
      const inInput = tag === "INPUT" || tag === "TEXTAREA" || document.activeElement?.isContentEditable;
      if (ev.key === "Escape") {
        el("modal-overlay").classList.add("hidden");
        openDrawer(false);
        return;
      }
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "z" && !inInput) {
        ev.preventDefault();
        el("btn-undo").click();
        return;
      }
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "s") {
        const saveEd = document.getElementById("pv-text-editor");
        if (saveEd && state.activeView?.editable) {
          ev.preventDefault();
          api("/api/v1/save", {
            method: "POST",
            body: JSON.stringify({ path: state.activeView.path, content: saveEd.value }),
          }).then(() => showToast("Saved atomically (Ctrl+S)"));
        }
        return;
      }
      if (inInput) return;

      if (ev.key === "/") {
        ev.preventDefault();
        el("search-input").focus();
      } else if (ev.key === "ArrowDown") {
        ev.preventDefault();
        if (state.entries.length) {
          state.activeIndex = Math.min(state.entries.length - 1, state.activeIndex + 1);
          renderVirtual();
        }
      } else if (ev.key === "ArrowUp") {
        ev.preventDefault();
        if (state.entries.length) {
          state.activeIndex = Math.max(0, state.activeIndex - 1);
          renderVirtual();
        }
      } else if (ev.key === "Enter" && state.activeIndex >= 0) {
        const ent = state.entries[state.activeIndex];
        if (ent) onEntryActivate(ent, state.activeIndex);
      } else if (ev.key === "Backspace") {
        ev.preventDefault();
        el("btn-up").click();
      }
    });

    // Live WebSocket updates
    try {
      const ws = new WebSocket(`ws://${location.host}/api/v1/ws`);
      ws.onmessage = () => {};
    } catch {}
  }

  setTheme(boot.darkMode !== false);
  bindEvents();
  loadHealthAndMounts();
  switchNav(state.nav, "all");
})();
