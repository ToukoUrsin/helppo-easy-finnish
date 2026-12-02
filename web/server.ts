// Helppo demo server: static files + one live endpoint (/api/ask).
// A question in Finnish or English goes to Adaption's Responses API. The model uses Adaption's file_search over a
// retrieval index of 25,744 Suomi.fi services (an Adaption dataset), picks one service and answers in Easy Finnish
// from that service's official text only, following the same blueprint used to build the Helppo dataset.
import { file } from "bun";
const PUB = import.meta.dir + "/public";
const KEY = process.env.ADAPTION_API_KEY || "";
const MODEL = process.env.MODEL || "deepseek-v4-flash";
const CATALOGUE = process.env.CATALOGUE_DATASET || "41b380dc-9047-4b5e-ba1b-40e2566323bf";
const DAILY_CAP = Number(process.env.DAILY_CAP || 400);
const INSTRUCTIONS = (await file(import.meta.dir + "/blueprint.txt").text()) + "\n\n" + (await file(import.meta.dir + "/assistant.txt").text());
const LIVE: { n: number; idx: Record<string, [string, string][]>; helppo: Record<string, string> } = await file(import.meta.dir + "/data/live.json").json();
const sf = file(import.meta.dir + "/data/saved.json");
const SAVED: Record<string, any> = (await sf.exists()) ? await sf.json() : {}; // answers from earlier live runs, shown when the live model is unavailable
const URL0 = "https://www.suomi.fi/palvelut/palvelu/";
const EXAMPLES = new Set<string>(((await file(PUB + "/data/examples.json").json()) as any[]).map(x => x.id));
const norm = (s: string) => (s || "").trim().toLowerCase().replace(/\s+/g, " ");
const qkey = (s: string) => norm(s).replace(/[^\p{L}\p{N} ]/gu, "");

let day = "", used = 0;
const perIp = new Map<string, number[]>();
function allow(ip: string) {
  const d = new Date().toISOString().slice(0, 10);
  if (d !== day) { day = d; used = 0; perIp.clear(); }
  if (used >= DAILY_CAP) return "cap";
  const now = Date.now(), win = (perIp.get(ip) || []).filter(t => now - t < 10 * 60_000);
  if (win.length >= 30) return "ip";
  win.push(now); perIp.set(ip, win); used++;
  return "ok";
}

// a retrieved chunk is "service: ...\nservice_en: ...\norganisation: ...\narea: ...\ntext: ..."
function parseChunk(t: string) {
  const m: Record<string, string> = {};
  const head = t.split("\ntext:")[0];
  for (const line of head.split("\n")) { const i = line.indexOf(": "); if (i > 0) m[line.slice(0, i).trim()] = line.slice(i + 2).trim(); }
  const ti = t.indexOf("\ntext:");
  return { service: m.service || "", organisation: m.organisation || "", area: m.area || "", text: ti >= 0 ? t.slice(ti + 6).trim().replace(/\[puhelinnumero\]\d+/g, "[puhelinnumero]") : "" }; // the index removed phone numbers; drop digits the removal left behind
}
function lookup(service: string, org: string, area?: string) {
  const c = LIVE.idx[norm(service) + "|" + norm(org)] || [];
  const hit = (area && c.find(x => x[1] === area)) || c[0];
  const row = hit && LIVE.helppo[hit[0]];
  return hit ? { id: hit[0], url: URL0 + hit[0], helppo_row: row && EXAMPLES.has(row) ? row : null } : { id: null, url: null, helppo_row: null }; // link only rows the Examples page shows (held-out rows)
}

// The model forgets the summary rule now and then, so the server names the question's language in the input.
function qLang(q: string) {
  const w = q.toLowerCase().match(/\p{L}+/gu) || [];
  const n = (re: RegExp) => w.filter(x => re.test(x)).length;
  const sv = n(/^(jag|och|hur|är|att|för|min|mitt|mina|kan|vad|var|när|ansöker|söker|om|det|ett|till|med|behöver|mig|vi|barn|bidrag)$/) + (/å/.test(q) ? 2 : 0);
  const en = n(/^(the|i|my|how|what|do|does|to|is|in|of|for|can|where|need|and|a|an|get|apply|should|we|our|me|am|have|lost|want)$/);
  if (sv >= 2 && sv > en) return "sv";
  if (en >= 2 && !/[äöå]/i.test(q)) return "en";
  return "fi";
}
const LANG_NOTE: Record<string, string> = { en: "\n\n(Kysymys on englanniksi. Kirjoita vastauksen loppuun lyhyt tiivistelmä englanniksi omalle rivilleen, alkaen sanoilla \"In English:\".)", sv: "\n\n(Kysymys on ruotsiksi. Kirjoita vastauksen loppuun lyhyt tiivistelmä ruotsiksi omalle rivilleen, alkaen sanoilla \"På svenska:\".)", fi: "" };

async function ask(q: string) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 50_000);
  const t0 = Date.now();
  try {
    const call = () => fetch("https://api.prod.adaptionlabs.ai/api/v1/responses", {
      method: "POST", signal: ctl.signal,
      headers: { Authorization: "Bearer " + KEY, "Content-Type": "application/json" },
      body: JSON.stringify({ model: MODEL, instructions: INSTRUCTIONS, input: q + LANG_NOTE[qLang(q)], temperature: 0.2, max_output_tokens: 8000, max_tool_calls: 3,
        tools: [{ type: "file_search", dataset_ids: [CATALOGUE], search_mode: "hybrid" }] }),
    });
    let r = await call();
    for (let i = 0; i < 2 && r.status === 429; i++) { await Bun.sleep(4000 * (i + 1)); r = await call(); } // Adaption's rate limit is per account: wait and retry before giving up
    if (r.status === 429) throw new Error("busy");
    if (!r.ok) throw new Error("upstream " + r.status);
    const j: any = await r.json();
    const searches: any[] = []; const seen: Record<string, any> = {};
    for (const it of j.output || []) if (it.type === "file_search_call") {
      const found = (it.results || []).map((x: any) => { const c = parseChunk(x.text || ""); seen[norm(c.service) + "|" + norm(c.organisation)] = c; return { service: c.service, organisation: c.organisation, area: c.area }; });
      searches.push({ queries: it.queries || [], found });
    }
    let text = String(j.output_text || "").replace(/<think>[\s\S]*?<\/think>/g, "").replace(/\s*\[S\d+\]/g, "").trim();
    if (!text) return { cached: false, model: MODEL, seconds: Math.round((Date.now() - t0) / 100) / 10, searches, service: null, answer: "" }; // no final answer after the searches: shown as "no service fits"
    const m = text.match(/^\**PALVELU:?\**\s*(.+)$/m);
    let service: any = null;
    if (m) {
      text = text.replace(m[0], "").trim();
      const [name, org] = m[1].split("|").map(s => s.trim());
      if (name && !/^ei löytynyt/i.test(name)) {
        const c = seen[norm(name) + "|" + norm(org || "")] || Object.values(seen).find((x: any) => norm(x.service) === norm(name));
        service = { service: c?.service || name, organisation: c?.organisation || org || "", area: c?.area || "", text: c?.text || "", ...lookup(c?.service || name, c?.organisation || org || "", c?.area) };
      }
    }
    return { cached: false, model: MODEL, seconds: Math.round((Date.now() - t0) / 100) / 10, searches, service, answer: service ? text : "" };
  } finally { clearTimeout(t); }
}

const TYPES: Record<string, string> = { html: "text/html; charset=utf-8", js: "text/javascript; charset=utf-8", css: "text/css; charset=utf-8", json: "application/json; charset=utf-8", woff2: "font/woff2", svg: "image/svg+xml", png: "image/png", csv: "text/csv; charset=utf-8", jsonl: "application/x-ndjson; charset=utf-8", txt: "text/plain; charset=utf-8", md: "text/markdown; charset=utf-8", ico: "image/x-icon" };
const ZIP = new Set(["html", "js", "css", "json", "svg", "txt", "md"]);
const GZ = new Map<string, Uint8Array>(); // gzip once per file, kept in memory (static files never change in a deploy)

Bun.serve({
  port: Number(process.env.PORT || 8080),
  async fetch(req, server) {
    const url = new URL(req.url);
    if (url.pathname === "/api/ask" && req.method === "POST") {
      let body: any = {};
      try { body = await req.json(); } catch {}
      const q = String(body.question || "").trim().replace(/\s+/g, " ");
      if (q.length < 3) return Response.json({ error: "Write a question first." }, { status: 400 });
      if (q.length > 300) return Response.json({ error: "Keep the question under 300 characters." }, { status: 400 });
      const saved = SAVED[qkey(q)];
      const ip = req.headers.get("fly-client-ip") || server.requestIP(req)?.address || "?";
      const gate = KEY ? allow(ip) : "cap";
      const why = gate === "ip" ? "You have asked many questions in 10 minutes." : gate === "cap" ? "The live demo has reached today's limit." : "";
      if (gate !== "ok") return saved ? Response.json({ ...saved, cached: true, reason: why }) : Response.json({ error: why + " Try one of the example questions, or come back later." }, { status: 429 });
      try { return Response.json(await ask(q)); }
      catch (e: any) {
        const busy = e?.message === "busy";
        if (saved) return Response.json({ ...saved, cached: true, reason: busy ? "The live model is busy right now." : "The live model did not answer in time." });
        return Response.json({ error: busy ? "The live model is busy right now (Adaption rate limit). Try again in a minute." : "The live model did not answer in time. Try again." }, { status: 503 });
      }
    }
    if (url.pathname === "/healthz") return new Response("ok");
    if (/^\/(ask|results|data|e\/r\d{4})\/?$/.test(url.pathname)) return new Response(null, { status: 302, headers: { Location: "/#" + url.pathname.replace(/\/$/, "") } }); // the app routes by hash
    let p = decodeURIComponent(url.pathname);
    if (p.includes("..")) return new Response("Not found", { status: 404 });
    if (p === "/" || p === "/index.html") p = "/index.html";
    else if (!p.includes(".")) return new Response('<!doctype html><meta charset="utf-8"><title>Not found</title><p style="font:16px system-ui;margin:3em">Page not found. <a href="/">Helppo home</a></p>', { status: 404, headers: { "Content-Type": "text/html; charset=utf-8" } });
    const f = file(PUB + p);
    if (!(await f.exists())) return new Response("Not found", { status: 404 });
    const ext = p.split(".").pop() || "";
    const long = /\/(fonts|assets)\//.test(p);
    const hdr: Record<string, string> = { "Content-Type": TYPES[ext] || "application/octet-stream", "Cache-Control": long ? "public, max-age=31536000, immutable" : "public, max-age=300", "Vary": "Accept-Encoding" };
    if (ZIP.has(ext) && f.size < 3_000_000 && (req.headers.get("accept-encoding") || "").includes("gzip")) {
      let z = GZ.get(p);
      if (!z) { z = Bun.gzipSync(new Uint8Array(await f.arrayBuffer())); GZ.set(p, z); }
      return new Response(z, { headers: { ...hdr, "Content-Encoding": "gzip" } });
    }
    return new Response(f, { headers: { "Content-Type": TYPES[ext] || "application/octet-stream", "Cache-Control": long ? "public, max-age=31536000, immutable" : "public, max-age=300" } });
  },
});
console.log("helppo up");
