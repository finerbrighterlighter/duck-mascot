/* Duck builder: stacks pre-rendered layers from catalog.json. No framework, no network calls
   besides catalog.json. compose() matches duckgen/builder.py compose(). */
"use strict";

const SLOTS = ["head", "body", "ground"];

function compose(cat, sel) {
  // sel: {palette, face, beak, head, body, ground}; returns {svg, spec}
  let layers = cat.palettes[sel.palette].layers.slice();
  layers = layers.concat(cat.faces[sel.face].layers[sel.palette], cat.beaks[sel.beak].layers[sel.palette]);
  const spec = JSON.parse(JSON.stringify(cat.palettes[sel.palette].spec));
  const swap = Object.assign({}, spec.swap || {}, cat.faces[sel.face].swap, cat.beaks[sel.beak].swap);
  if (Object.keys(swap).length) spec.swap = swap;
  const adds = [];
  SLOTS.forEach((slot, rank) => {
    const id = sel[slot];
    if (!id) return;
    const o = cat.slots[slot].find((x) => x.id === id);
    if (!o) return;
    o.layers.forEach((l) => layers.push(Object.assign({}, l, { z: l.z + 0.1 * rank })));
    adds.push(JSON.parse(JSON.stringify(o.add)));
  });
  if (adds.length) spec.add = adds;
  layers = layers.map((l, i) => [l, i]).sort((a, b) => a[0].z - b[0].z || a[1] - b[1]).map((x) => x[0]);
  const body = layers.map((l) => `<g id="${l.id}">${l.svg}</g>`).join("");
  return { svg: cat.head + body + "</svg>\n", spec };
}

if (typeof module !== "undefined") module.exports = { compose };

/* ---------- page ---------- */
if (typeof document !== "undefined") {
  const $ = (s) => document.querySelector(s);
  const state = { palette: "duck", face: "open", beak: "closed", head: "", body: "", ground: "", left: false, bg: "white" };
  let cat = null;

  const params = new URLSearchParams(location.search);
  const KEYS = { c: "palette", f: "face", b: "beak", h: "head", y: "body", g: "ground" };
  for (const [k, v] of Object.entries(KEYS)) if (params.get(k) !== null) state[v] = params.get(k);
  state.left = params.get("l") === "1";
  if (params.get("bg")) state.bg = params.get("bg");

  const label = (s) => s.replace(/[-_]/g, " ");

  function chips(container, items, key, withNone) {
    container.innerHTML = "";
    const list = withNone ? [["", "none"]].concat(items) : items;
    for (const [value, text] of list) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = text;
      b.setAttribute("aria-pressed", String(state[key] === value));
      b.addEventListener("click", () => { state[key] = value; render(); });
      container.appendChild(b);
    }
  }

  function tightViewBox(svgEl) {
    const g = svgEl.querySelector("#all");
    const bb = g.getBBox();
    const pad = Math.max(bb.width, bb.height) * 0.06;
    const size = Math.max(bb.width, bb.height) + 2 * pad;
    const x = bb.x + bb.width / 2 - size / 2, y = bb.y + bb.height / 2 - size / 2;
    return `${x.toFixed(1)} ${y.toFixed(1)} ${size.toFixed(1)} ${size.toFixed(1)}`;
  }

  function current() {
    const out = compose(cat, state);
    let svg = out.svg.replace(/(<svg[^>]*>)/, "$1<g id=\"all\">").replace(/<\/svg>\n$/, "</g></svg>\n");
    if (state.left) {
      svg = svg.replace('<g id="all">', '<g id="all" transform="translate(512 0) scale(-1 1)">');
      out.spec.mirror = true;
    }
    return { svg, spec: out.spec };
  }

  function render() {
    for (const [k, v] of Object.entries(KEYS)) if (!(v in state)) state[v] = "";
    const { svg, spec } = current();
    const stage = $("#stage");
    stage.innerHTML = svg;
    const el = stage.querySelector("svg");
    el.removeAttribute("width"); el.removeAttribute("height");
    el.setAttribute("viewBox", tightViewBox(el));
    el.setAttribute("role", "img");
    el.setAttribute("aria-label", "Your duck");
    stage.dataset.bg = state.bg;
    $("#spec").textContent = JSON.stringify(spec, null, 1);
    // controls
    chips($("#c-palette"), Object.keys(cat.palettes).map((p) => [p, p === "duck" ? "classic" : label(p)]), "palette");
    chips($("#c-face"), Object.keys(cat.faces).map((f) => [f, label(f)]), "face");
    chips($("#c-beak"), Object.keys(cat.beaks).map((b) => [b, b]), "beak");
    for (const slot of SLOTS) chips($("#c-" + slot), cat.slots[slot].map((o) => [o.id, o.label]), slot, true);
    chips($("#c-bg"), [["white", "white"], ["grey", "grey"], ["yellow", "yellow"], ["navy", "navy"]], "bg");
    $("#left").setAttribute("aria-pressed", String(state.left));
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(KEYS)) if (state[v]) q.set(k, state[v]);
    if (state.left) q.set("l", "1");
    if (state.bg !== "white") q.set("bg", state.bg);
    history.replaceState(null, "", "?" + q.toString());
  }

  function exportSvg() {
    const el = $("#stage svg").cloneNode(true);
    el.setAttribute("width", "1024"); el.setAttribute("height", "1024");
    el.removeAttribute("role"); el.removeAttribute("aria-label");
    return `<!-- ${cat.credit} -->\n` + new XMLSerializer().serializeToString(el);
  }

  function download(name, blob) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  function flash(msg) { const s = $("#status"); s.textContent = msg; setTimeout(() => { s.textContent = ""; }, 2000); }

  $("#left").addEventListener("click", () => { state.left = !state.left; render(); });
  $("#random").addEventListener("click", () => {
    const pick = (a) => a[Math.floor(Math.random() * a.length)];
    state.palette = pick(Object.keys(cat.palettes)); state.face = pick(Object.keys(cat.faces));
    for (const slot of SLOTS) state[slot] = Math.random() < 0.5 ? pick(cat.slots[slot]).id : "";
    render();
  });
  $("#dl-svg").addEventListener("click", () => download("duck.svg", new Blob([exportSvg()], { type: "image/svg+xml" })));
  $("#dl-png").addEventListener("click", () => {
    const img = new Image();
    img.onload = () => {
      const c = document.createElement("canvas"); c.width = 1024; c.height = 1024;
      c.getContext("2d").drawImage(img, 0, 0, 1024, 1024);
      c.toBlob((b) => download("duck.png", b), "image/png");
    };
    img.src = URL.createObjectURL(new Blob([exportSvg()], { type: "image/svg+xml" }));
  });
  $("#copy-link").addEventListener("click", () => navigator.clipboard.writeText(location.href).then(() => flash("Link copied")));
  $("#copy-spec").addEventListener("click", () => navigator.clipboard.writeText($("#spec").textContent).then(() => flash("Spec copied")));

  fetch("catalog.json").then((r) => r.json()).then((c) => { cat = c; $("#credit").textContent = c.credit; render(); });
}
