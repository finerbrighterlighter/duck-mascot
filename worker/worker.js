// Worker `duck-builder` (duck.htunteza.com). Static files come from out/builder as assets. The Worker runs
// only for two paths (run_worker_first in ~/Sandbox/cloudflare/duck-builder/wrangler.jsonc):
//   /q            the share view: index.html plus Open Graph tags, so chat apps show this duck
//   /preview.png  that duck mid-quack, 400 px, drawn once with resvg and then cached
// The duck comes from the link parameters only; nothing is stored and nothing about visitors is kept.
import { initWasm, Resvg } from "./vendor/resvg/index.mjs";
import wasm from "./vendor/resvg/index_bg.wasm";
import cat from "../out/builder/catalog.json";
import B from "../duckgen/builder_web/builder.js";
import { handle } from "./share.js";

let ready = null;  // resvg starts once per isolate, on the first preview
async function renderPng(svg, size) {
  if (!ready) ready = initWasm(wasm);
  await ready;
  return new Resvg(svg, { fitTo: { mode: "width", value: size } }).render().asPng();
}

export default {
  fetch: (request, env, ctx) => handle(request, env, ctx, { cat, B, renderPng, cache: caches.default }),
};
