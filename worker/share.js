// The share-view logic of the Worker, without Cloudflare-only parts, so Node tests can run it.
// The chat-card picture is a static file made by the kit build (previews/<colour>-<background>.png):
// it shows only the duck's colour and background, and the text only counts what the stage will reveal. The Worker draws nothing,
// so every request stays far inside the free plan's CPU limit.
const NOINDEX = "noindex, nofollow, noarchive";

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");

export function ogTags(origin, cat, B, search) {
  const { sel } = B.readSel(cat, search);
  const q = B.selQuery(cat, sel);
  const [title, line] = B.cardText(cat, sel);  // a teaser: the stage does the reveal
  const tags = [
    ["property", "og:type", "website"],
    ["property", "og:title", title],
    ["property", "og:description", line],
    ["property", "og:url", `${origin}/q${q ? "?" + q : ""}`],
    ["property", "og:image", `${origin}/previews/${sel.palette}-${B.bgOf(cat, sel)}.png?v=${cat.version}`],
    ["property", "og:image:width", "1200"],
    ["property", "og:image:height", "630"],
    ["property", "og:image:alt", "A cartoon duck with its beak open, saying Quack!"],
    ["name", "twitter:card", "summary_large_image"],
  ];
  return tags.map(([k, n, v]) => `<meta ${k}="${n}" content="${esc(v)}">`).join("");
}

export async function handle(request, env, { cat, B }) {
  const url = new URL(request.url);
  if (url.pathname !== "/q") return env.ASSETS.fetch(request);
  if (request.method !== "GET" && request.method !== "HEAD") return new Response("Method not allowed", { status: 405 });
  const page = await env.ASSETS.fetch(new Request(new URL("/", url), request));
  const html = (await page.text()).replace("</head>", `${ogTags(url.origin, cat, B, url.search)}</head>`);
  const headers = new Headers(page.headers);
  headers.set("Content-Type", "text/html; charset=utf-8");
  headers.set("X-Robots-Tag", NOINDEX);
  headers.set("Cache-Control", "public, max-age=300");
  headers.delete("Content-Length"); headers.delete("ETag");
  return new Response(request.method === "HEAD" ? null : html, { status: 200, headers });
}
