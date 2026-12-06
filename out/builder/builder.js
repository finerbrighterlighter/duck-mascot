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

/* Quack: the beak layers swap for the quack pieces (mouth, lower, upper, sound). quackFrame()
   matches duckgen/builder.py compose_quack() (tested in Node). */
function quackLayers(cat, sel) {
  const rest = sortedLayers(cat, sel).layers.filter((l) => !/^beak(-\d+)?$/.test(l.id));
  return rest.concat(cat.quack.layers[sel.palette]).sort((a, b) => (a.z - b.z) || (a.r - b.r));
}

function quackBody(cat, layers, deg, show) {
  const [hx, hy] = cat.quack.hinge;
  return layers.map((l) => {
    if (l.id === "beak-lower" || (cat.quack.riders || []).includes(l.id)) return `<g id="${l.id}" transform="rotate(${deg} ${hx} ${hy})">${l.svg}</g>`;
    if (l.id === "beak-mouth" || l.id === "sound") return `<g id="${l.id}" opacity="${show ? 1 : 0}">${l.svg}</g>`;
    return `<g id="${l.id}">${l.svg}</g>`;
  }).join("");
}

function quackFrame(cat, sel, deg, show) {
  return cat.head + quackBody(cat, quackLayers(cat, sel), deg, show) + "</svg>\n";
}

/* degrees of the lower beak at time t (ms) on the catalog timeline */
function quackAngle(cat, t) {
  const keys = cat.quack.timeline.keys;
  for (let i = 1; i < keys.length; i++) {
    const [t0, d0] = keys[i - 1], [t1, d1] = keys[i];
    if (t <= t1) return t1 === t0 ? d1 : d0 + (d1 - d0) * (t - t0) / (t1 - t0);
  }
  return keys[keys.length - 1][1];
}

/* times (ms) in one cycle where the beak starts to open: the quack sound starts there */
function quackStarts(cat) {
  const keys = cat.quack.timeline.keys, out = [];
  for (let i = 1; i < keys.length; i++) if (keys[i - 1][1] === 0 && keys[i][1] > 0) out.push(keys[i - 1][0]);
  return out;
}

/* AAC in MP4 needs the 2-byte AudioSpecificConfig (AAC-LC). Safari's AudioEncoder hands over a whole
   ES descriptor instead; muxed as is, players find "0 channels" and stay silent. Always write our own. */
const AAC_RATES = [96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350];
function aacMeta(meta, rate, channels) {
  const f = AAC_RATES.indexOf(rate), asc = new Uint8Array([(2 << 3) | (f >> 1), ((f & 1) << 7) | (channels << 3)]);
  return { ...meta, decoderConfig: { ...(meta && meta.decoderConfig), codec: "mp4a.40.2", sampleRate: rate, numberOfChannels: channels, description: asc } };
}
/* AAC encoders put 2112 priming samples before the sound, and the MP4 has no edit list to skip them:
   the picture starts that much later, so beak and quack stay together. Opus carries its pre-skip in its header. */
function videoDelayMs(codec, rate) { return codec === "aac" ? 2112 / rate * 1000 : 0; }

/* ---- shared by the page, the share view and the Worker ---- */
const BGS = { white: "#ffffff", grey: "#f2f2f2", yellow: "#ffdc00", navy: "#00205b" };  // = catalog "backgrounds" (tested)

/* the duck in a link: ?c=navy&f=wink&b=open&l=1&bg=navy&<group>=<id>,<id>. Unknown values drop (listed in
   `dropped`); unknown keys are ignored. bg is null until someone picks one: then bgOf() follows the colour. */
function readSel(cat, search) {
  const q = new URLSearchParams(search), dropped = [];
  const ok = (key, set, dflt) => { const v = q.get(key); if (v === null) return dflt; if (set.has(v)) return v; dropped.push(`${key}=${v}`); return dflt; };
  const sel = { palette: ok("c", new Set(Object.keys(cat.palettes)), "duck"), face: ok("f", new Set(Object.keys(cat.faces)), "open"),
    beak: ok("b", new Set(Object.keys(cat.beaks)), "closed"), left: q.get("l") === "1", bg: ok("bg", new Set(Object.keys(BGS)), null), picks: {} };
  for (const g of cat.groups) {
    const v = q.get(g.id); if (!v) continue;
    const ids = new Set(g.options.map((o) => o.id));
    let list = [...new Set(v.split(","))].filter((id) => ids.has(id) || (dropped.push(`${g.id}=${id}`), false));
    list = g.multi ? list.sort() : list.slice(0, 1);
    if (list.length) sel.picks[g.id] = list;
  }
  return { sel, dropped };
}
function selQuery(cat, sel) {
  const q = new URLSearchParams();
  if (sel.palette !== "duck") q.set("c", sel.palette);
  if (sel.face !== "open") q.set("f", sel.face);
  if (sel.beak !== "closed") q.set("b", sel.beak);
  if (sel.left) q.set("l", "1");
  if (sel.bg) q.set("bg", sel.bg);
  for (const g of cat.groups) {
    const list = (sel.picks || {})[g.id] || [];
    if (list.length) q.set(g.id, (g.multi ? list.slice().sort() : list).join(","));
  }
  return q.toString();
}
function bgOf(cat, sel) { return sel.bg || (cat.palettes[sel.palette] || {}).bg || "white"; }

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
/* one quack frame as a framed SVG: square view with room for the open beak and the sound lines;
   bg = a colour or null (transparent); smil = the looping animation for the animated SVG download */
function quackSvg(cat, sel, deg, show, bg, smil) {
  const layers = quackLayers(cat, sel);
  const vb = square(boxOf(layers, sel.left), 0.05);
  const head = cat.head.replace('viewBox="0 0 512 512"', `viewBox="${vb}"`);
  const [vx, vy, vw, vh] = vb.split(" ");
  const rect = bg ? `<rect x="${vx}" y="${vy}" width="${vw}" height="${vh}" fill="${bg}"/>` : "";
  const flip = sel.left ? ' transform="translate(512 0) scale(-1 1)"' : "";
  let body = quackBody(cat, layers, deg, show);
  if (smil) {
    const { cycle, keys } = cat.quack.timeline, [hx, hy] = cat.quack.hinge, open = cat.quack.openDeg;
    const kt = keys.map(([t]) => (t / cycle).toFixed(4)).join(";");
    const rot = keys.map(([, d]) => `${d} ${hx} ${hy}`).join(";");
    const op = keys.map(([, d]) => (d / open).toFixed(2)).join(";");
    const anim = () => `dur="${cycle / 1000}s" repeatCount="indefinite" keyTimes="${kt}" values="VALUES" calcMode="linear"`;
    for (const id of ["beak-lower"].concat(cat.quack.riders || [])) {  // the lower beak and what hangs under it
      body = body.replace(new RegExp(`(<g id="${id}" transform="[^"]*">)`), `$1<animateTransform attributeName="transform" type="rotate" ${anim().replace("VALUES", rot)}/>`)
        .replace(new RegExp(`(<g id="${id}") transform="[^"]*"`), "$1");  // the animation owns the transform
    }
    body = body.replace(/(<g id="(beak-mouth|sound)" opacity="0">)/g, `$1<animate attributeName="opacity" ${anim().replace("VALUES", op)}/>`);
  }
  return `${head}${rect}<g${flip}>${body}</g></svg>`;
}
/* the chat-card title: the picture shows the colour, the title names the rest */
function duckTitle(cat, sel) {
  const items = [];
  for (const g of cat.groups) for (const id of (sel.picks || {})[g.id] || []) {
    const o = g.options.find((x) => x.id === id); if (o) items.push(o.label.toLowerCase());
  }
  return `A quacking ${cat.palettes[sel.palette].label.toLowerCase()} duck` + (items.length ? `: ${items.join(", ")}` : "");
}
/* the stage reveals the duck one line per tap: [label, value] in a fixed order; default parts are left out */
function stageLines(cat, sel) {
  const lines = [["Colour", cat.palettes[sel.palette].label]];
  if (sel.face !== "open") lines.push(["Face", cat.faces[sel.face].label]);
  if (sel.beak !== "closed") lines.push(["Beak", cat.beaks[sel.beak].label]);
  for (const g of cat.groups) {
    const names = ((sel.picks || {})[g.id] || []).map((id) => (g.options.find((o) => o.id === id) || {}).label).filter(Boolean);
    if (names.length) lines.push([g.label, names.slice(0, 3).join(", ") + (names.length > 3 ? ` +${names.length - 3} more` : "")]);
  }
  if (sel.left) lines.push(["Facing", "Left"]);
  return lines;
}
/* the chat card teases: no colour, no items; only how many things the stage will reveal */
function cardText(cat, sel) {
  const n = stageLines(cat, sel).length - 1;  // everything after the colour, which the picture shows
  return ["Someone sent you a duck", "Tap it to hear it quack." + (n ? ` It has ${n} ${n === 1 ? "thing" : "things"} to show you.` : "")];
}
/* the sharer's two buttons, [label, action] each (or null): phones get the share sheet first (it has Copy);
   computers get Copy link first, because a desktop share menu (macOS Safari) has no Copy */
function shareButtons(fmt, env) {
  if (fmt === "link") {
    if (!env.share) return [["Copy link", "copy-link"], null];
    return env.touch ? [["Share link", "share-link"], ["Copy link", "copy-link"]] : [["Copy link", "copy-link"], ["Share…", "share-link"]];
  }
  return env.files ? [["Share", "share-file"], ["Download", "download"]] : [["Download", "download"], null];
}
function quackBlockedBy(cat, sel) {
  return cat.quack.blocks.some((id) => Object.values(sel.picks || {}).some((l) => l.includes(id)));
}

if (typeof module !== "undefined") module.exports = { compose, quackFrame, quackAngle, quackStarts, aacMeta, videoDelayMs,
  BGS, readSel, selQuery, bgOf, quackSvg, quackBlockedBy, duckTitle, stageLines, cardText, shareButtons };

/* ------------------------------------------------------------------ page */
if (typeof document !== "undefined") (function () {
  const $ = (s, root) => (root || document).querySelector(s);
  const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let cat = null;
  let state = { palette: "duck", face: "open", beak: "closed", picks: {}, left: false, bg: null };  // bg null: follows the colour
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

  /* ---- quack ---- */
  const quackBlocked = () => quackBlockedBy(cat, state);
  const voices = [];
  function quackSound() {
    if (!voices.length) for (let i = 0; i < 3; i++) { const a = new Audio("sounds/quack.mp3"); a.preload = "auto"; voices.push(a); }
    const a = voices.find((v) => v.paused || v.ended) || voices[0];
    try { a.currentTime = 0; const p = a.play(); if (p && p.catch) p.catch(() => {}); } catch (e) { /* no sound is fine */ }
  }
  let quackRun = 0;
  function quack(silent) {
    if (quackBlocked()) return;
    if (!silent) quackSound();
    if (REDUCED) return;  // sound only; the beak does not move
    bubble();
    const run = ++quackRun;
    const { layers } = sortedLayers(cat, state);
    const vb = square(boxOf(layers, state.left), 0.06);
    const stage = $("#stage");
    const flip = state.left ? ' transform="translate(512 0) scale(-1 1)"' : "";
    stage.innerHTML = `${cat.head.replace('viewBox="0 0 512 512"', `viewBox="${vb}"`)}<g${flip}>${quackBody(cat, quackLayers(cat, state), 0, false)}</g></svg>`;
    const el = $("svg", stage);
    el.removeAttribute("width"); el.removeAttribute("height");
    el.setAttribute("role", "img"); el.setAttribute("aria-label", describe() + ", quacking");
    const lower = $("#beak-lower", el), mouth = $("#beak-mouth", el), sound = $("#sound", el);
    const [hx, hy] = cat.quack.hinge, open = cat.quack.openDeg, end = cat.quack.timeline.keys[3][0];  // one quack: open, hold, close
    const t0 = performance.now();
    (function frame(now) {
      if (run !== quackRun) return;
      const t = now - t0, d = quackAngle(cat, Math.min(t, end));
      lower.setAttribute("transform", `rotate(${d.toFixed(2)} ${hx} ${hy})`);
      mouth.setAttribute("opacity", (d / open).toFixed(2)); sound.setAttribute("opacity", (d / open).toFixed(2));
      if (t < end) requestAnimationFrame(frame); else renderStage();
    })(t0);
  }

  /* animated downloads: frame boxes include the open beak and the sound lines */
  const quackDoc = (deg, show, bg, smil) => quackSvg(cat, state, deg, show, bg, smil);
  function exportQuackSvg() {
    const bg = $("#with-bg").checked ? BGS[bgOf(cat, state)] : null;
    const doc = quackDoc(0, false, bg, true).replace('width="512" height="512"', 'width="1024" height="1024"');
    download("duck-quack.svg", new Blob([`<!-- ${cat.credit} -->\n${doc}\n`], { type: "image/svg+xml" }));
  }
  function svgToPixels(svg, size) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => {
        const c = document.createElement("canvas"); c.width = size; c.height = size;
        const g = c.getContext("2d"); g.drawImage(img, 0, 0, size, size);
        resolve(g.getImageData(0, 0, size, size).data);
      };
      img.onerror = reject;
      img.src = dataUrl(svg);
    });
  }
  /* the quacking duck as a GIF Blob; bg = a colour, or null for a transparent GIF */
  async function makeQuackGif(bg) {
      const { GIFEncoder, quantize, applyPalette } = await import("./vendor/gifenc.esm.js");
      const size = 512, step = 40, { cycle } = cat.quack.timeline, open = cat.quack.openDeg;
      const frames = [];
      for (let t = 0; t < cycle; t += step) {
        const d = Math.round(quackAngle(cat, t) * 100) / 100;
        const last = frames[frames.length - 1];
        if (last && last.d === d) { last.delay += step; continue; }  // still frames merge into one
        frames.push({ d, delay: step });
      }
      const pixels = [];
      for (const f of frames) pixels.push(await svgToPixels(quackDoc(f.d, f.d > 0, bg, false).replace(/<g id="(beak-mouth|sound)" opacity="[01]">/g,
        (m, id) => `<g id="${id}" opacity="${(f.d / open).toFixed(2)}">`), size));
      const sample = new Uint8ClampedArray(pixels[0].length * 2);
      sample.set(pixels[0]); sample.set(pixels[Math.min(2, pixels.length - 1)], pixels[0].length);
      const fmt = bg ? "rgb565" : "rgba4444";
      const palette = quantize(sample, 256, bg ? {} : { format: fmt, oneBitAlpha: true, clearAlpha: true, clearAlphaThreshold: 127 });
      const clear = bg ? -1 : palette.findIndex((c) => c[3] === 0);
      const gif = GIFEncoder();
      frames.forEach((f, i) => gif.writeFrame(applyPalette(pixels[i], palette, fmt), size, size,
        clear >= 0 ? { palette, delay: f.delay, transparent: true, transparentIndex: clear } : { palette, delay: f.delay }));
      gif.finish();
      return new Blob([gif.bytes()], { type: "image/gif" });
  }
  async function exportQuackGif() {
    const btn = $("#dl-gif"); btn.disabled = true; say("Making the GIF…");
    try {
      download("duck-quack.gif", await makeQuackGif($("#with-bg").checked ? BGS[bgOf(cat, state)] : null));  // no background: transparent
      say("GIF ready.");
    } catch (e) {
      say("The GIF could not be made in this browser. The animated SVG still works.");
    } finally { btn.disabled = quackBlocked(); }
  }

  /* video with sound: frames drawn on the audio clock, so picture and quack stay in step */
  function videoType() {
    if (!window.MediaRecorder) return null;
    // H.264 + AAC in MP4 plays everywhere (phones, chats); else WebM. Plain "video/mp4" is last:
    // some browsers fill it with VP9, which phones may not play.
    for (const [mime, ext] of [["video/mp4;codecs=avc1.42E01E,mp4a.40.2", "mp4"], ["video/mp4;codecs=avc1,mp4a", "mp4"],
      ["video/mp4;codecs=avc1", "mp4"], ["video/webm;codecs=vp9,opus", "webm"], ["video/webm;codecs=vp8,opus", "webm"],
      ["video/webm", "webm"], ["video/mp4", "mp4"]]) {
      if (MediaRecorder.isTypeSupported(mime)) return { mime, ext };
    }
    return null;
  }
  function svgToImage(svg) {
    return new Promise((resolve, reject) => { const img = new Image(); img.onload = () => resolve(img); img.onerror = reject; img.src = dataUrl(svg); });
  }
  const VIDEO = { size: 720, fps: 30, cycles: 2 };
  function quackImages() {
    const open = cat.quack.openDeg, bg = BGS[bgOf(cat, state)], images = new Map();
    return async (d) => {
      const k = d.toFixed(1);
      if (!images.has(k)) images.set(k, await svgToImage(quackDoc(+k, false, bg, false)
        .replace(/<g id="(beak-mouth|sound)" opacity="[01]">/g, (m, id) => `<g id="${id}" opacity="${(+k / open).toFixed(2)}">`)));
      return images.get(k);
    };
  }
  async function firstConfig(Coder, configs) {
    for (const c of configs) { try { if ((await Coder.isConfigSupported(c.config)).supported) return c; } catch (e) { /* next */ } }
    return null;
  }
  /* MP4 made offline with WebCodecs: one moov box with the real length (players show the right time),
     every frame and every quack placed by timestamp, no waiting for real time */
  async function encodeQuackMp4() {
    const { size, fps, cycles } = VIDEO, { cycle } = cat.quack.timeline, total = cycle * cycles;
    const vc = await firstConfig(VideoEncoder, [
      { mux: "avc", config: { codec: "avc1.42001f", width: size, height: size, bitrate: 2500000, framerate: fps, avc: { format: "avc" } } },
      { mux: "avc", config: { codec: "avc1.4d0028", width: size, height: size, bitrate: 2500000, framerate: fps, avc: { format: "avc" } } },
      { mux: "vp9", config: { codec: "vp09.00.10.08", width: size, height: size, bitrate: 2500000, framerate: fps } }]);
    const rate = 48000, channels = 2;
    const ac = await firstConfig(AudioEncoder, [
      { mux: "aac", config: { codec: "mp4a.40.2", sampleRate: rate, numberOfChannels: channels, bitrate: 128000 } },
      { mux: "opus", config: { codec: "opus", sampleRate: rate, numberOfChannels: channels, bitrate: 96000 } }]);
    if (!vc || !ac) return null;
    const { Muxer, ArrayBufferTarget } = await import("./vendor/mp4-muxer.mjs");
    const muxer = new Muxer({ target: new ArrayBufferTarget(), fastStart: "in-memory",
      video: { codec: vc.mux, width: size, height: size, frameRate: fps },
      audio: { codec: ac.mux, numberOfChannels: channels, sampleRate: rate } });
    let failed = null;
    const venc = new VideoEncoder({ output: (c, m) => muxer.addVideoChunk(c, m), error: (e) => { failed = e; } });
    venc.configure(vc.config);
    const aenc = new AudioEncoder({ output: (c, m) => muxer.addAudioChunk(c, m && m.decoderConfig && ac.mux === "aac" ? aacMeta(m, rate, channels) : m),
      error: (e) => { failed = e; } });
    aenc.configure(ac.config);
    // sound: mix every quack into one buffer as long as the video, offline
    const ctx = new OfflineAudioContext(channels, Math.round(rate * total / 1000), rate);
    const buf = await ctx.decodeAudioData(await (await fetch("sounds/quack.mp3")).arrayBuffer());
    for (let c = 0; c < cycles; c++) for (const s of quackStarts(cat)) {
      const src = ctx.createBufferSource(); src.buffer = buf; src.connect(ctx.destination); src.start((c * cycle + s) / 1000);
    }
    const mix = await ctx.startRendering();
    const block = 1024;
    for (let o = 0; o < mix.length; o += block) {
      const n = Math.min(block, mix.length - o), data = new Float32Array(n * channels);
      for (let ch = 0; ch < channels; ch++) data.set(mix.getChannelData(ch).subarray(o, o + n), ch * n);
      const ad = new AudioData({ format: "f32-planar", sampleRate: rate, numberOfFrames: n, numberOfChannels: channels, timestamp: Math.round(o / rate * 1e6), data });
      aenc.encode(ad); ad.close();
    }
    // picture: one frame every 1000/fps ms, drawn from the same timeline
    const frameFor = quackImages();
    const canvas = document.createElement("canvas"); canvas.width = size; canvas.height = size;
    const g = canvas.getContext("2d");
    const frames = Math.round(total * fps / 1000), delay = videoDelayMs(ac.mux, rate);
    for (let i = 0; i < frames; i++) {
      const t = i * 1000 / fps;
      g.drawImage(await frameFor(quackAngle(cat, (((t - delay) % cycle) + cycle) % cycle)), 0, 0, size, size);
      const vf = new VideoFrame(canvas, { timestamp: Math.round(t * 1000), duration: Math.round(1e6 / fps) });
      venc.encode(vf, { keyFrame: i % fps === 0 }); vf.close();
      if (venc.encodeQueueSize > 8) await new Promise((r) => setTimeout(r, 0));
    }
    await venc.flush(); await aenc.flush(); venc.close(); aenc.close();
    if (failed) throw failed;
    muxer.finalize();
    return new Blob([muxer.target.buffer], { type: "video/mp4" });
  }
  /* the quacking duck as a video with sound: { blob, ext }, or null when this browser cannot make one */
  async function makeQuackVideo() {
    const mp4 = window.VideoEncoder && window.AudioEncoder && window.OfflineAudioContext ? await encodeQuackMp4() : null;
    return mp4 ? { blob: mp4, ext: "mp4" } : recordQuackVideo();
  }
  async function exportQuackVideo() {
    const btn = $("#dl-video");
    btn.disabled = true; say("Making the video…");
    try {
      const v = await makeQuackVideo();
      if (!v) { say("This browser cannot make video. Try the GIF."); return; }
      download(`duck-quack.${v.ext}`, v.blob); say(v.ext === "mp4" ? "Video ready (MP4 with sound)." : "Video ready (WebM with sound).");
    } catch (e) {
      say("The video could not be made in this browser. Try the GIF.");
    } finally { btn.disabled = quackBlocked(); }
  }
  /* fallback for browsers without WebCodecs: record in real time, frames drawn on the audio clock */
  async function recordQuackVideo() {
    const type = videoType();
    if (!type) return null;
    say("Recording the quack… (about 4 seconds)");
    {
      const { size, fps, cycles } = VIDEO, { cycle } = cat.quack.timeline;
      const total = cycle * cycles;
      const frameFor = quackImages();
      for (let t = 0; t <= cycle; t += 1000 / fps) await frameFor(quackAngle(cat, t));  // decode every frame before recording
      const canvas = document.createElement("canvas"); canvas.width = size; canvas.height = size;
      const g = canvas.getContext("2d");
      const draw = async (t) => g.drawImage(await frameFor(quackAngle(cat, ((t % cycle) + cycle) % cycle)), 0, 0, size, size);
      await draw(0);
      const ac = new (window.AudioContext || window.webkitAudioContext)();
      const buf = await ac.decodeAudioData(await (await fetch("sounds/quack.mp3")).arrayBuffer());
      const dest = ac.createMediaStreamDestination();
      const stream = canvas.captureStream(0);  // frames are pushed by hand, stamped when drawn
      const vtrack = stream.getVideoTracks()[0];
      stream.addTrack(dest.stream.getAudioTracks()[0]);
      const rec = new MediaRecorder(stream, { mimeType: type.mime, videoBitsPerSecond: 2500000 });
      const chunks = [];
      rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
      const done = new Promise((resolve) => { rec.onstop = resolve; });
      rec.start();
      const t0 = ac.currentTime + 0.15;  // a short lead-in on the first, closed frame
      for (let c = 0; c < cycles; c++) for (const s of quackStarts(cat)) {
        const src = ac.createBufferSource(); src.buffer = buf; src.connect(dest); src.start(t0 + (c * cycle + s) / 1000);
      }
      await new Promise((resolve) => {
        let next = 0;  // frame clock on the audio clock: one frame per 1000/fps ms of audio time
        (async function frame() {
          const t = (ac.currentTime - t0) * 1000;
          if (t >= next - 1000 / fps) {
            await draw(Math.max(0, Math.min(t, total)));
            if (vtrack.requestFrame) vtrack.requestFrame();
            next = t + 1000 / fps;
          }
          if (t < total + 100) requestAnimationFrame(frame); else resolve();
        })();
      });
      rec.stop(); await done; ac.close();
      return { blob: new Blob(chunks, { type: type.mime.split(";")[0] }), ext: type.ext };
    }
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
    stage.dataset.bg = bgOf(cat, state);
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
    const q = selQuery(cat, state);
    history.replaceState(null, "", q ? "?" + q : location.pathname);
  }

  function render(animate) {
    renderStage(animate);
    renderTabs();
    renderPanel();
    $("#undo").disabled = !undo.length; $("#redo").disabled = !redo.length;
    const blocked = quackBlocked();
    for (const id of ["#quack", "#dl-gif", "#dl-video", "#dl-quack-svg"]) $(id).disabled = blocked;
    for (const id of ["#quack", "#dl-gif", "#dl-video", "#dl-quack-svg"]) $(id).title = blocked ? "Take off the item on the beak to quack" : "";
    for (const b of document.querySelectorAll("#bgs input")) b.checked = b.value === bgOf(cat, state);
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
    const bg = $("#with-bg").checked ? BGS[bgOf(cat, state)] : null;
    const doc = svgDoc(layers, vb, state.left, bg, true).replace('width="512" height="512"', `width="${size}" height="${size}"`);
    return `<!-- ${cat.credit} -->\n${doc}\n`;
  }
  function download(name, blob) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);  // Safari asks "View or Download" first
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
    const side = $(".side"), bar = $(".bar"), root = document.documentElement.style;
    const set = () => { root.setProperty("--bar", bar.offsetHeight + "px"); root.setProperty("--sticky", side.offsetHeight + bar.offsetHeight + "px"); };
    if (window.ResizeObserver) { const ro = new ResizeObserver(set); ro.observe(side); ro.observe(bar); }
    set();
  }

  /* ---- share view (/q): one page for the maker and the friend ---- */
  /* one page, three modes by path: / builder, /share the sharer's page, /q the stage a friend opens */
  const SHARE = /\/share(\.html)?$/.test(location.pathname);
  const STAGE = /\/q$/.test(location.pathname);
  const TITLE = "A quacking duck";
  let shareFmt = "link", shareNone = false, shareFile = null, shareJob = 0, shareUrl = null;
  const dir = () => location.pathname.replace(/[^/]*$/, "");
  const stageLink = () => { const q = selQuery(cat, state); return `${location.origin}${dir()}q${q ? "?" + q : ""}`; };
  const shareLink = stageLink;
  function renderShare() {
    const blocked = quackBlocked();
    if (blocked && shareFmt && shareFmt !== "link") shareFmt = null;
    if (shareFmt !== "gif") shareNone = false;
    for (const r of document.querySelectorAll('#share-bgs input')) r.checked = shareNone ? r.value === "none" : r.value === bgOf(cat, state);
    $("#sbg-none-label").hidden = shareFmt !== "gif";
    for (const r of document.querySelectorAll('#share-formats input')) {
      r.checked = r.value === shareFmt;
      r.disabled = blocked && r.value !== "link";
      r.parentElement.title = r.disabled ? "Take off the item on the beak to quack" : "";
    }
    $("#share-hint").hidden = blocked;
    const q = selQuery(cat, state);
    $("#share-edit").href = "./" + (q ? "?" + q : "");
    $("#share-page").href = "q" + (q ? "?" + q : "");
  }
  function sharePreview(node) { const box = $("#share-preview"); box.replaceChildren(node); }
  let shareActs = [null, null];
  function shareSendLabel() {
    const env = { touch: matchMedia("(pointer: coarse)").matches, share: !!navigator.share,
      files: !!(shareFile && navigator.canShare && navigator.canShare({ files: [shareFile] })) };
    const [main, alt] = shareActs = shareButtons(shareFmt, env);
    $("#share-send").textContent = main[0];
    $("#share-dl").hidden = !alt;
    if (alt) $("#share-dl").textContent = alt[0];
  }
  function shareDo(action) {
    const title = cardText(cat, state)[0];
    if (action === "share-link") navigator.share({ title, url: shareLink() }).catch(() => {});
    else if (action === "copy-link") copyText(shareLink(), "Link copied.");
    else if (action === "share-file" && shareFile) navigator.share({ files: [shareFile] }).catch(() => {});
    else if (action === "download" && shareFile) download(shareFile.name, shareFile);
  }
  async function prepareShare() {
    const job = ++shareJob;
    shareFile = null; $("#share-send").disabled = true; $("#share-dl").hidden = true;
    if (shareUrl) { URL.revokeObjectURL(shareUrl); shareUrl = null; }
    if (!shareFmt) return;
    if (shareFmt === "link") {
      const card = document.createElement("div"); card.className = "link-card";
      const img = new Image(); img.alt = "";
      img.src = `previews/${state.palette}-${bgOf(cat, state)}.png?v=${cat.version}`;  // the same file chat apps show
      const text = document.createElement("div");
      const [title, line] = cardText(cat, state);
      const b = document.createElement("b"); b.textContent = title;
      const d = document.createElement("span"); d.className = "d"; d.textContent = line;
      const u = document.createElement("span"); u.textContent = shareLink().replace(/^https?:\/\//, "");
      text.append(b, d, u); card.append(img, text);
      const note = document.createElement("p"); note.className = "hint";
      note.textContent = "The card keeps the surprise: your friend taps the duck to see the rest.";
      const wrap = document.createElement("div"); wrap.className = "link-wrap"; wrap.append(card, note);
      sharePreview(wrap);
      $("#share-send").disabled = false; shareSendLabel();
      return;
    }
    const p = document.createElement("p"); p.className = "hint";
    p.textContent = shareFmt === "video" ? "Making the video…" : "Making the GIF…"; sharePreview(p);
    try {
      let blob, name;
      if (shareFmt === "gif") { blob = await makeQuackGif(shareNone ? null : BGS[bgOf(cat, state)]); name = "duck-quack.gif"; }
      else {
        const v = await makeQuackVideo();
        if (!v) throw new Error("no video");
        blob = v.blob; name = `duck-quack.${v.ext}`;
      }
      if (job !== shareJob) return;  // the visitor changed something meanwhile
      shareFile = new File([blob], name, { type: blob.type });
      shareUrl = URL.createObjectURL(blob);
      let el;
      if (shareFmt === "gif") { el = new Image(); el.alt = "The quacking duck (GIF)"; if (shareNone) el.className = "gif-none"; }
      else { el = document.createElement("video"); el.controls = true; el.loop = true; el.playsInline = true; el.muted = true; el.autoplay = true; el.setAttribute("aria-label", "The quacking duck (video with sound)"); }
      el.src = shareUrl; sharePreview(el);
      $("#share-send").disabled = false; shareSendLabel();
    } catch (e) {
      if (job !== shareJob) return;
      const err = document.createElement("p"); err.className = "hint";
      err.textContent = shareFmt === "video" ? "This browser cannot make the video. Try the GIF or the link." : "This browser cannot make the GIF. Try the link.";
      sharePreview(err);
    }
  }
  function shareSend() { if (shareActs[0]) shareDo(shareActs[0][1]); }
  function shareStart() {
    document.body.classList.add("share-mode");
    document.title = TITLE;
    $("#share").hidden = false;
    const stage = $("#stage");
    stage.tabIndex = 0; stage.setAttribute("role", "button"); stage.setAttribute("aria-label", "Make the duck quack");
    stage.addEventListener("click", () => quack());
    stage.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); quack(); } });
    $("#share-formats").addEventListener("change", (e) => { shareFmt = e.target.value; renderShare(); prepareShare(); });
    $("#share-bgs").addEventListener("change", (e) => {
      if (e.target.value === "none") shareNone = true; else { shareNone = false; state.bg = e.target.value; }
      render(); renderShare(); prepareShare();
    });
    $("#share-send").addEventListener("click", shareSend);
    $("#share-dl").addEventListener("click", () => { if (shareActs[1]) shareDo(shareActs[1][1]); });
    renderShare();
    prepareShare();  // Link is ready at once: nothing to make
    if (!REDUCED) setTimeout(() => quack(true), 500);  // one silent quack on arrival: sound needs a tap
  }

  /* ---- stage (/q): what a friend sees. The duck builds itself, quacks once; a tap quacks with sound ---- */
  function bubble() {
    if (!STAGE || REDUCED) return;
    const b = document.createElement("span"); b.className = "sv-bubble"; b.textContent = "Quack!"; b.setAttribute("aria-hidden", "true");
    $("#sv-duck").append(b);
    b.addEventListener("animationend", () => b.remove());
  }
  let svLines = [], svShown = 0;
  function stageJump() {
    const st = $("#stage");
    if (REDUCED || !st.animate) return;
    st.animate([{ transform: "translateY(0) scale(1, 1)" }, { transform: "translateY(2%) scale(1.04, .94)", offset: .15 },
      { transform: "translateY(-16%) scale(.97, 1.05)", offset: .5 }, { transform: "translateY(1%) scale(1.05, .95)", offset: .82 },
      { transform: "translateY(0) scale(1, 1)" }], { duration: 520, easing: "ease-out" });
  }
  function stageDots() {
    const dots = $("#sv-dots");
    dots.replaceChildren(...svLines.map((_, i) => { const d = document.createElement("span"); if (i < svShown) d.className = "on"; return d; }));
    dots.hidden = svShown >= svLines.length;
  }
  /* every line and the button take their place on arrival (invisible), so a tap never moves anything;
     the duck gets the height that is left */
  function stageFit() {
    const view = $("#stage-view"), duck = $("#sv-duck"), end = $("#sv-make");
    const pad = parseFloat(getComputedStyle(view).paddingBottom) || 0;
    const rest = end.getBoundingClientRect().bottom - view.getBoundingClientRect().top + pad - duck.offsetHeight;  // content, not the full-screen minimum
    const room = window.innerHeight - rest;
    const size = Math.max(160, Math.min(room, window.innerWidth * 0.84, window.innerHeight * 0.5));
    document.documentElement.style.setProperty("--duck", Math.floor(size) + "px");
  }
  function stageTap() {
    stageJump();
    quack();
    if (svShown < svLines.length) {
      const li = $("#sv-lines").children[svShown];
      li.classList.add("on");
      const [k, v] = svLines[svShown++];
      $("#sv-said").textContent = `${k}: ${v}`;
      stageDots();
      $("#sv-hint").textContent = svShown < svLines.length ? "Tap again" : "Tap to quack";
      const last = svShown === svLines.length ? $("#sv-make") : li;
      if (last === $("#sv-make")) last.classList.add("on");
      if (last.getBoundingClientRect().bottom > window.innerHeight) last.scrollIntoView({ block: "nearest", behavior: REDUCED ? "auto" : "smooth" });
    }
  }
  function stageStart() {
    const bg = bgOf(cat, state), q = selQuery(cat, state);
    document.body.classList.add("stage-mode");
    document.body.dataset.bg = bg;
    const meta = document.querySelector('meta[name="theme-color"]'); if (meta) meta.content = BGS[bg];
    document.title = duckTitle(cat, state);
    $("#stage-view").hidden = false;
    const stage = $("#stage");
    $("#sv-duck").append(stage);
    $("#sv-title").textContent = duckTitle(cat, state);
    $("#sv-make").href = "./" + (q ? "?" + q : "");
    svLines = stageLines(cat, state); svShown = 0; stageDots();
    const list = $("#sv-lines");
    list.classList.toggle("many", svLines.length > 6);
    list.replaceChildren(...svLines.map(([k, v]) => {
      const li = document.createElement("li"); li.setAttribute("aria-hidden", "true");
      const a = document.createElement("span"); a.className = "k"; a.textContent = k;
      const b = document.createElement("span"); b.className = "v"; b.textContent = v;
      li.append(a, b); return li;
    }));
    stageFit();
    window.addEventListener("resize", () => { if (!svShown) stageFit(); });  // never resize the duck once lines show
    if (document.fonts) document.fonts.ready.then(() => { if (!svShown) stageFit(); });  // the page font changes line wraps
    stage.tabIndex = 0; stage.setAttribute("role", "button"); stage.setAttribute("aria-label", "Tap the duck: it quacks and shows the next part");
    stage.addEventListener("click", stageTap);
    stage.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); stageTap(); } });
    if (!REDUCED && !quackBlocked()) setTimeout(() => quack(true), 1300);  // after the duck has built itself; silent: sound needs a tap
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
    $("#quack").addEventListener("click", quack);
    $("#dl-quack-svg").addEventListener("click", exportQuackSvg);
    $("#dl-gif").addEventListener("click", exportQuackGif);
    $("#dl-video").addEventListener("click", exportQuackVideo);
    $("#copy-link").addEventListener("click", () => copyText(location.href, "Link copied."));
    $("#share-open").addEventListener("click", () => { const q = selQuery(cat, state); location.href = "share" + (q ? "?" + q : ""); });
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
    const { sel, dropped } = readSel(cat, location.search);
    state = sel;
    if (dropped.length) say(`This link has parts the builder does not know (${dropped.join(", ")}). They were left out.`);
  }

  fetch("catalog.json", { credentials: "same-origin" })
    .then((r) => { if (!r.ok || !(r.headers.get("content-type") || "").includes("json")) throw new Error("session"); return r.json(); })
    .then((c) => {
      cat = c;
      $("#credit").textContent = c.credit;
      fromUrl(); wire();
      if (STAGE) stageStart();  // before the first render: the duck builds itself in its new place
      render(true);
      if (SHARE) shareStart();
      document.body.classList.remove("loading");
    })
    .catch(() => {
      document.body.classList.remove("loading");
      $("#stage").innerHTML = `<p class="error">The duck parts did not load. Your sign-in may have ended: reload the page to sign in again.</p>`;
    });
})();
