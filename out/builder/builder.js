/* Duck builder. Stacks pre-rendered layers from catalog.json; no framework, no network calls
   besides catalog.json. compose() matches duckgen/builder.py compose() (tested in Node). */
"use strict";

function sortedLayers(cat, sel) {
  const p = sel.palette;
  let layers = cat.palettes[p].layers.slice().concat(cat.faces[sel.face].layers[p], cat.beaks[sel.beak].layers[p]);
  const adds = [];
  for (const g of cat.groups) {
    const chosen = new Set(((sel.picks || {})[g.id]) || []);
    for (const o of g.options) {
      if (chosen.has(o.id)) { layers = layers.concat(o.layers); adds.push(JSON.parse(JSON.stringify(o.add))); }
    }
  }
  const order = layers.map((l, i) => i).sort((a, b) =>
    (layers[a].z - layers[b].z) || (layers[a].r - layers[b].r) || (a - b));
  return { layers: order.map((i) => layers[i]), adds };
}

function compose(cat, sel) {
  const { layers, adds } = sortedLayers(cat, sel);
  const spec = JSON.parse(JSON.stringify(cat.palettes[sel.palette].spec));
  const swap = Object.assign({}, spec.swap || {}, cat.faces[sel.face].swap, cat.beaks[sel.beak].swap);
  if (Object.keys(swap).length) spec.swap = swap;
  if (adds.length) spec.add = adds;
  const body = layers.map((l) => `<g id="${l.id}">${l.svg}</g>`).join("");
  return { svg: cat.head + body + "</svg>\n", spec };
}

if (typeof module !== "undefined") module.exports = { compose };

/* ------------------------------------------------------------------ page */
if (typeof document !== "undefined") (function () {
  const $ = (s, root) => (root || document).querySelector(s);
  const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const BGS = { white: "#ffffff", grey: "#f2f2f2", yellow: "#ffdc00", navy: "#00205b" };
  let cat = null;
  let state = { palette: "duck", face: "open", beak: "closed", picks: {}, left: false, bg: "white" };
  let tab = "start";
  const undo = [], redo = [];
  let lastGroup = null, lastTime = 0;
  const tileCache = new Map();

  /* ---- state and history ---- */
  const clone = (s) => JSON.parse(JSON.stringify(s));
  function commit(next, group) {
    const now = Date.now();
    const coalesce = group && group === lastGroup && now - lastTime < 500;
    if (!coalesce) { undo.push(clone(state)); if (undo.length > 50) undo.shift(); }
    redo.length = 0;
    lastGroup = group || null; lastTime = now;
    state = next;
    render();
  }
  function stepBack() { if (!undo.length) return; redo.push(clone(state)); state = undo.pop(); lastGroup = null; render(); }
  function stepForward() { if (!redo.length) return; undo.push(clone(state)); state = redo.pop(); lastGroup = null; render(); }

  /* ---- geometry ---- */
  function boxOf(layers, left) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const l of layers) {
      const [a, b, c, d] = l.box;
      x0 = Math.min(x0, a); y0 = Math.min(y0, b); x1 = Math.max(x1, c); y1 = Math.max(y1, d);
    }
    if (left) [x0, x1] = [512 - x1, 512 - x0];
    return [x0, y0, x1, y1];
  }
  function square(box, pad, min) {
    const [x0, y0, x1, y1] = box;
    const size = Math.max(x1 - x0, y1 - y0, min || 0) * (1 + 2 * pad);
    const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    return `${(cx - size / 2).toFixed(1)} ${(cy - size / 2).toFixed(1)} ${size.toFixed(1)} ${size.toFixed(1)}`;
  }
  function svgDoc(layers, viewBox, left, bg, withIds) {
    const head = cat.head.replace('viewBox="0 0 512 512"', `viewBox="${viewBox}"`);
    const body = layers.map((l) => withIds ? `<g id="${l.id}">${l.svg}</g>` : `<g>${l.svg}</g>`).join("");
    const flip = left ? ' transform="translate(512 0) scale(-1 1)"' : "";
    const [vx, vy, vw, vh] = viewBox.split(" ");
    const rect = bg ? `<rect x="${vx}" y="${vy}" width="${vw}" height="${vh}" fill="${bg}"/>` : "";
    return `${head}${rect}<g${flip}>${body}</g></svg>`;
  }
  const dataUrl = (svg) => "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);

  /* ---- thumbnails (cached per tab + colour + face + beak) ---- */
  function thumb(sel, focusLayers) {
    const { layers } = sortedLayers(cat, sel);
    const box = focusLayers ? boxOf(focusLayers) : boxOf(layers);
    return dataUrl(svgDoc(layers, square(box, focusLayers ? 0.35 : 0.06, focusLayers ? 90 : 0), false, null, false));
  }
  function tileFor(key, make) {
    if (!tileCache.has(key)) tileCache.set(key, make());
    return tileCache.get(key);
  }
  const base = () => ({ palette: state.palette, face: state.face, beak: state.beak, picks: {} });

  /* ---- labels for people ---- */
  function describe() {
    const bits = [`${cat.palettes[state.palette].label} duck`, `${cat.faces[state.face].label.toLowerCase()} face`];
    if (state.beak === "open") bits.push("open beak");
    for (const g of cat.groups) for (const id of state.picks[g.id] || []) {
      const o = g.options.find((x) => x.id === id); if (o) bits.push(o.label.toLowerCase());
    }
    if (state.left) bits.push("facing left");
    return bits.join(", ");
  }

  /* ---- rendering ---- */
  function renderStage(animate) {
    const { layers } = sortedLayers(cat, state);
    const vb = square(boxOf(layers, state.left), 0.06);
    const stage = $("#stage");
    stage.innerHTML = svgDoc(layers, vb, state.left, null, true);
    const el = $("svg", stage);
    el.removeAttribute("width"); el.removeAttribute("height");
    el.setAttribute("role", "img"); el.setAttribute("aria-label", describe());
    stage.dataset.bg = state.bg;
    if (animate && !REDUCED && el.animate) {
      const groups = el.querySelectorAll(":scope > g > g");
      groups.forEach((g, i) => {
        const [dx, dy] = layers[i].o;
        if (!dx && !dy) return;
        g.animate([{ transform: `translate(${state.left ? -dx : dx}px, ${dy}px)`, opacity: 0.2 }, { transform: "none", opacity: 1 }],
          { duration: 650, delay: 120 + i * 25, easing: "cubic-bezier(.2,.7,.2,1)", fill: "backwards" });
      });
    }
  }

  function tile(name, type, value, checked, label, src) {
    const id = `t-${name}-${value || "none"}`;
    return `<label class="tile" for="${id}"><input id="${id}" type="${type}" name="${name}" value="${value}"${checked ? " checked" : ""}>` +
      (src ? `<img src="${src}" alt="" width="96" height="96" loading="lazy" decoding="async">` : `<span class="none" aria-hidden="true">∅</span>`) +
      `<span class="tl">${label}</span></label>`;
  }

  function renderPanel() {
    const panel = $("#panel");
    const k = `${state.palette}|${state.face}|${state.beak}`;
    let html = "";
    if (tab === "start") {
      html = `<div class="grid" role="group" aria-label="Start from a duck">` + cat.starts.map((s) =>
        `<button type="button" class="tile" data-start="${s.variant}"><img src="${tileFor("start|" + s.variant, () => thumb(s.sel))}" alt="" width="96" height="96" loading="lazy" decoding="async"><span class="tl">${s.variant.replace(/-/g, " ")}</span></button>`).join("") + `</div>`;
    } else if (tab === "colour") {
      html = `<fieldset class="grid"><legend class="vh">Colour</legend>` + Object.entries(cat.palettes).map(([id, p]) =>
        tile("palette", "radio", id, state.palette === id, p.label,
          tileFor(`pal|${id}|${state.face}|${state.beak}`, () => thumb({ palette: id, face: state.face, beak: state.beak, picks: {} })))).join("") + `</fieldset>`;
    } else if (tab === "face") {
      html = `<fieldset class="grid"><legend class="vh">Expression</legend>` + Object.entries(cat.faces).map(([id, f]) =>
        tile("face", "radio", id, state.face === id, f.label,
          tileFor(`face|${id}|${state.palette}|${state.beak}`, () => thumb({ palette: state.palette, face: id, beak: state.beak, picks: {} },
            cat.faces[id].layers[state.palette])))).join("") + `</fieldset>` +
        `<div class="row"><label class="check"><input type="checkbox" id="beak-open"${state.beak === "open" ? " checked" : ""}> Open beak</label>` +
        `<label class="check"><input type="checkbox" id="face-left"${state.left ? " checked" : ""}> Face left</label></div>`;
    } else {
      const g = cat.groups.find((x) => x.id === tab);
      const chosen = state.picks[g.id] || [];
      const type = g.multi ? "checkbox" : "radio";
      html = `<fieldset class="grid"><legend class="vh">${g.label}</legend>` +
        (g.multi ? "" : tile(g.id, "radio", "", !chosen.length, "None", null)) +
        g.options.map((o) => tile(g.id, type, o.id, chosen.includes(o.id), o.label,
          tileFor(`opt|${o.id}|${k}`, () => thumb(Object.assign(base(), { picks: { [g.id]: [o.id] } }), o.layers)))).join("") +
        `</fieldset>` + (g.multi && chosen.length ? `<button type="button" class="link" id="clear-group">Remove all ${g.label.toLowerCase()} items</button>` : "");
    }
    panel.innerHTML = html;
    panel.setAttribute("aria-labelledby", `tab-${tab}`);
  }

  function renderTabs() {
    for (const b of document.querySelectorAll("#tabs [role=tab]")) {
      const on = b.dataset.tab === tab;
      b.setAttribute("aria-selected", String(on)); b.tabIndex = on ? 0 : -1;
      const g = cat.groups.find((x) => x.id === b.dataset.tab);
      const n = g ? (state.picks[g.id] || []).length : 0;
      b.querySelector(".n").textContent = n ? String(n) : "";
    }
  }

  function syncUrl() {
    const q = new URLSearchParams();
    if (state.palette !== "duck") q.set("c", state.palette);
    if (state.face !== "open") q.set("f", state.face);
    if (state.beak !== "closed") q.set("b", state.beak);
    if (state.left) q.set("l", "1");
    if (state.bg !== "white") q.set("bg", state.bg);
    for (const g of cat.groups) if ((state.picks[g.id] || []).length) q.set(g.id, state.picks[g.id].join(","));
    history.replaceState(null, "", q.toString() ? "?" + q : location.pathname);
  }

  function render(animate) {
    renderStage(animate);
    renderTabs();
    renderPanel();
    $("#undo").disabled = !undo.length; $("#redo").disabled = !redo.length;
    for (const b of document.querySelectorAll("#bgs input")) b.checked = b.value === state.bg;
    syncUrl();
  }

  /* ---- actions ---- */
  function say(msg) { const s = $("#status"); s.textContent = msg; clearTimeout(say.t); say.t = setTimeout(() => { s.textContent = ""; }, 3500); }
  function copyText(text, done) {
    const fallback = () => {
      const box = $("#copy-fallback"); box.hidden = false; box.value = text; box.focus(); box.select();
      say("Press Ctrl+C to copy the selected text.");
    };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(() => say(done), fallback);
    else fallback();
  }
  function exportSvg(size) {
    const { layers } = sortedLayers(cat, state);
    const vb = square(boxOf(layers, state.left), 0.06);
    const bg = $("#with-bg").checked ? BGS[state.bg] : null;
    const doc = svgDoc(layers, vb, state.left, bg, true).replace('width="512" height="512"', `width="${size}" height="${size}"`);
    return `<!-- ${cat.credit} -->\n${doc}\n`;
  }
  function download(name, blob) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  function randomDuck() {
    const pick = (a) => a[Math.floor(Math.random() * a.length)];
    const next = { palette: pick(Object.keys(cat.palettes)), face: pick(Object.keys(cat.faces)),
      beak: Math.random() < 0.15 ? "open" : "closed", picks: {}, left: state.left, bg: state.bg };
    for (const g of cat.groups) if (Math.random() < (g.multi ? 0.3 : 0.4)) next.picks[g.id] = [pick(g.options).id];
    commit(next);
  }
  const variantNames = () => new Set(cat.starts.map((s) => s.variant).concat(cat.excluded));

  function onPanelChange(e) {
    const t = e.target;
    const next = clone(state);
    if (t.id === "beak-open") next.beak = t.checked ? "open" : "closed";
    else if (t.id === "face-left") next.left = t.checked;
    else if (t.name === "palette") next.palette = t.value;
    else if (t.name === "face") next.face = t.value;
    else {
      const g = cat.groups.find((x) => x.id === t.name); if (!g) return;
      if (g.multi) {
        const set = new Set(next.picks[g.id] || []);
        t.checked ? set.add(t.value) : set.delete(t.value);
        next.picks[g.id] = g.options.map((o) => o.id).filter((id) => set.has(id));
      } else next.picks[g.id] = t.value ? [t.value] : [];
      if (!next.picks[g.id].length) delete next.picks[g.id];
    }
    commit(next, t.name || t.id);
    const again = document.getElementById(t.id); if (again) again.focus();
  }

  function trackSticky() {
    // the sticky stage's real height, so scrolled-to tiles and focus never sit under it
    const side = $(".side");
    const set = () => document.documentElement.style.setProperty("--sticky", side.offsetHeight + "px");
    if (window.ResizeObserver) new ResizeObserver(set).observe(side);
    set();
  }

  function wire() {
    trackSticky();
    $("#panel").addEventListener("change", onPanelChange);
    $("#panel").addEventListener("click", (e) => {
      const b = e.target.closest("[data-start]");
      if (b) {
        const s = cat.starts.find((x) => x.variant === b.dataset.start);
        commit(Object.assign(clone(s.sel), { left: state.left, bg: state.bg })); say(`Started from ${s.variant.replace(/-/g, " ")}.`);
      }
      if (e.target.id === "clear-group") { const next = clone(state); delete next.picks[tab]; commit(next); }
    });
    $("#tabs").addEventListener("click", (e) => { const b = e.target.closest("[role=tab]"); if (b) { tab = b.dataset.tab; renderTabs(); renderPanel(); } });
    $("#tabs").addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      const tabs = [...document.querySelectorAll("#tabs [role=tab]")];
      const i = tabs.findIndex((b) => b.dataset.tab === tab);
      const j = (i + (e.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
      tab = tabs[j].dataset.tab; renderTabs(); renderPanel(); tabs[j].focus(); e.preventDefault();
    });
    $("#undo").addEventListener("click", stepBack);
    $("#redo").addEventListener("click", stepForward);
    $("#random").addEventListener("click", randomDuck);
    $("#clear").addEventListener("click", () => { const next = clone(state); next.picks = {}; commit(next); say("Removed all items."); });
    $("#bgs").addEventListener("change", (e) => { state.bg = e.target.value; render(); });
    $("#dl-svg").addEventListener("click", () => download("duck.svg", new Blob([exportSvg(1024)], { type: "image/svg+xml" })));
    $("#dl-png").addEventListener("click", () => {
      const img = new Image();
      img.onload = () => {
        const c = document.createElement("canvas"); c.width = 1024; c.height = 1024;
        c.getContext("2d").drawImage(img, 0, 0, 1024, 1024);
        c.toBlob((b) => download("duck.png", b), "image/png");
      };
      img.src = dataUrl(exportSvg(1024));
    });
    $("#copy-link").addEventListener("click", () => copyText(location.href, "Link copied."));
    $("#copy-spec").addEventListener("click", () => {
      const name = $("#variant-name").value.trim();
      if (!/^[a-z0-9][a-z0-9-]*$/.test(name)) { say("Use lower-case letters, digits and dashes for the name."); $("#variant-name").focus(); return; }
      if (variantNames().has(name)) { say(`The kit already has a duck called ${name}. Choose another name.`); $("#variant-name").focus(); return; }
      const spec = compose(cat, state).spec;
      if (state.left) spec.mirror = true;
      copyText(`"${name}": ${JSON.stringify(spec)}`, "Variant line copied. Paste it into model/variants.json.");
    });
    document.addEventListener("keydown", (e) => {
      if (e.target.matches("input[type=text], textarea")) return;  // text fields keep their own undo
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); e.shiftKey ? stepForward() : stepBack(); }
    });
  }

  function fromUrl() {
    const q = new URLSearchParams(location.search);
    const dropped = [];
    const ok = (v, set, key) => { if (v === null) return null; if (set.has(v)) return v; dropped.push(`${key}=${v}`); return null; };
    state.palette = ok(q.get("c"), new Set(Object.keys(cat.palettes)), "c") || "duck";
    state.face = ok(q.get("f"), new Set(Object.keys(cat.faces)), "f") || "open";
    state.beak = ok(q.get("b"), new Set(Object.keys(cat.beaks)), "b") || "closed";
    state.left = q.get("l") === "1";
    state.bg = ok(q.get("bg"), new Set(Object.keys(BGS)), "bg") || "white";
    for (const g of cat.groups) {
      const v = q.get(g.id); if (!v) continue;
      const ids = new Set(g.options.map((o) => o.id));
      let list = v.split(",").filter((id) => ids.has(id) || (dropped.push(`${g.id}=${id}`), false));
      if (!g.multi) list = list.slice(0, 1);
      if (list.length) state.picks[g.id] = list;
    }
    if (dropped.length) say(`This link has parts the builder does not know (${dropped.join(", ")}). They were left out.`);
  }

  fetch("catalog.json", { credentials: "same-origin" })
    .then((r) => { if (!r.ok || !(r.headers.get("content-type") || "").includes("json")) throw new Error("session"); return r.json(); })
    .then((c) => {
      cat = c;
      $("#credit").textContent = c.credit;
      fromUrl(); wire(); render(true);
      document.body.classList.remove("loading");
    })
    .catch(() => {
      document.body.classList.remove("loading");
      $("#stage").innerHTML = `<p class="error">The duck parts did not load. Your sign-in may have ended: reload the page to sign in again.</p>`;
    });
})();
