// The share-view logic of the Worker, without Cloudflare-only imports, so Node tests can run it.
export const PREVIEW_SIZE = 400;
const NOINDEX = "noindex, nofollow, noarchive, noimageindex";

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");

/** The canonical query of the duck in `search`, with the catalog version: one cache entry per duck. */
export function previewQuery(cat, B, search) {
  const { sel } = B.readSel(cat, search);
  const q = B.selQuery(cat, sel);
  return (q ? q + "&" : "") + "v=" + cat.version;
}

/** The SVG for the preview: mid-quack (beak open, sound lines) on the duck's background; beak shut when an
    item sits on the beak. */
export function previewSvg(cat, B, search) {
  const { sel } = B.readSel(cat, search);
  const blocked = B.quackBlockedBy(cat, sel);
  return B.quackSvg(cat, sel, blocked ? 0 : cat.quack.openDeg, !blocked, B.BGS[B.bgOf(cat, sel)], false);
}

export function ogTags(origin, cat, B, search) {
  const q = previewQuery(cat, B, search);
  const page = `${origin}/q?${q.replace(/&?v=[^&]*$/, "")}`.replace(/\?$/, "");
  const tags = [
    ["property", "og:type", "website"],
    ["property", "og:title", "A quacking duck"],
    ["property", "og:description", "Made with the duck builder. Tap the duck to hear it, or make your own."],
    ["property", "og:url", page],
    ["property", "og:image", `${origin}/preview.png?${q}`],
    ["property", "og:image:width", String(PREVIEW_SIZE)],
    ["property", "og:image:height", String(PREVIEW_SIZE)],
    ["property", "og:image:alt", "A cartoon duck with its beak open, quacking"],
    ["name", "twitter:card", "summary"],
  ];
  return tags.map(([k, n, v]) => `<meta ${k}="${n}" content="${esc(v)}">`).join("");
}

export async function handle(request, env, ctx, { cat, B, renderPng, cache }) {
  const url = new URL(request.url);
  if (request.method !== "GET" && request.method !== "HEAD") return new Response("Method not allowed", { status: 405 });

  if (url.pathname === "/preview.png") {
    const canon = previewQuery(cat, B, url.search);
    if (url.search.slice(1) !== canon) {  // one address per duck: unknown parts and old versions redirect
      return new Response(null, { status: 301, headers: { Location: `/preview.png?${canon}`, "Cache-Control": "public, max-age=86400" } });
    }
    const hit = await cache.match(request.url);
    if (hit) return hit;
    const png = await renderPng(previewSvg(cat, B, url.search), PREVIEW_SIZE);
    const res = new Response(png, { headers: { "Content-Type": "image/png", "Cache-Control": "public, max-age=31536000, immutable", "X-Robots-Tag": NOINDEX } });
    ctx.waitUntil(cache.put(request.url, res.clone()));
    return res;
  }

  if (url.pathname === "/q") {
    const page = await env.ASSETS.fetch(new Request(new URL("/", url), request));
    const html = (await page.text()).replace("</head>", `${ogTags(url.origin, cat, B, url.search)}</head>`);
    const headers = new Headers(page.headers);
    headers.set("Content-Type", "text/html; charset=utf-8");
    headers.set("X-Robots-Tag", NOINDEX);
    headers.set("Cache-Control", "public, max-age=300");
    headers.delete("Content-Length"); headers.delete("ETag");
    return new Response(request.method === "HEAD" ? null : html, { status: 200, headers });
  }

  return env.ASSETS.fetch(request);
}
