// Worker `duck-builder` (duck.htunteza.com). Static files come from out/builder as assets. The Worker runs
// only for the share view /q (run_worker_first in ~/Sandbox/cloudflare/duck-builder/wrangler.jsonc): it
// returns index.html plus Open Graph tags, so chat apps show a picture and a title for the shared duck.
// The duck comes from the link parameters only; nothing is stored and nothing about visitors is kept.
import cat from "../out/builder/catalog.json";
import B from "../duckgen/builder_web/builder.js";
import { handle } from "./share.js";

export default { fetch: (request, env) => handle(request, env, { cat, B }) };
