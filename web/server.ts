// Helppo demo server: static files + one live endpoint (/api/ask) that answers a question about a real service
// with an Adaption-hosted model, grounded in the official text and two example rows from the Helppo dataset.
import { file } from "bun";
const PUB = import.meta.dir + "/public";
const KEY = process.env.ADAPTION_API_KEY || "";
const MODEL = "gemma-4-31b-it";
const DAILY_CAP = Number(process.env.DAILY_CAP || 400);
const BLUEPRINT = await file(import.meta.dir + "/blueprint.txt").text();
const ROWS: Record<string, any> = await file(import.meta.dir + "/data/ask.json").json(); // row_id -> {context, question_fi, answer, ex:[row_id,row_id]}

let day = "", used = 0;
const perIp = new Map<string, number[]>();
function allow(ip: string) {
  const d = new Date().toISOString().slice(0, 10);
  if (d !== day) { day = d; used = 0; perIp.clear(); }
  if (used >= DAILY_CAP) return "cap";
  const now = Date.now(), win = (perIp.get(ip) || []).filter(t => now - t < 10 * 60_000);
  if (win.length >= 8) return "ip";
  win.push(now); perIp.set(ip, win); used++;
  return "ok";
}

async function ask(row: any, q: string) {
  const ex = (row.ex || []).map((id: string) => ROWS[id]).filter(Boolean)
    .map((e: any) => `ESIMERKKI\n${e.context}\n\nKysymys: ${e.question_fi}\nVastaus: ${e.answer}`).join("\n\n---\n\n");
  const input = (ex ? ex + "\n\n---\n\n" : "") + `${row.context}\n\nKysymys: ${q}\nVastaus:`;
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 45_000);
  try {
    const r = await fetch("https://api.prod.adaptionlabs.ai/api/v1/responses", {
      method: "POST", signal: ctl.signal,
      headers: { Authorization: "Bearer " + KEY, "Content-Type": "application/json" },
      body: JSON.stringify({ model: MODEL, instructions: BLUEPRINT, input, max_output_tokens: 700 }),
    });
    if (!r.ok) throw new Error("upstream " + r.status);
    const j: any = await r.json();
    const text = (j.output_text || "").trim();
    if (!text) throw new Error("empty");
    return text;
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
      const row = ROWS[String(body.row_id || "")];
      const q = String(body.question || "").trim().replace(/\s+/g, " ");
      if (!row) return Response.json({ error: "Choose a service first." }, { status: 400 });
      if (q.length < 3) return Response.json({ error: "Write a question first." }, { status: 400 });
      if (q.length > 300) return Response.json({ error: "Keep the question under 300 characters." }, { status: 400 });
      const ip = req.headers.get("fly-client-ip") || server.requestIP(req)?.address || "?";
      const gate = KEY ? allow(ip) : "cap";
      const cached = { cached: true, question: row.question_fi, answer: row.answer };
      if (gate !== "ok") return Response.json({ ...cached, reason: gate === "ip" ? "Too many questions from you in 10 minutes." : "The live demo has reached today's limit." });
      try { return Response.json({ cached: false, answer: await ask(row, q), model: MODEL }); }
      catch (e) { return Response.json({ ...cached, reason: "The live model did not answer in time." }); }
    }
    if (url.pathname === "/healthz") return new Response("ok");
    let p = decodeURIComponent(url.pathname);
    if (p.includes("..")) return new Response("Not found", { status: 404 });
    if (p === "/" || !p.includes(".")) p = "/index.html";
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
