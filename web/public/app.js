"use strict";
const $ = s => document.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v; else if (k.startsWith("on")) n.addEventListener(k.slice(2), v); else if (v !== false && v != null) n.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c != null && c !== false) n.append(c.nodeType ? c : String(c));
  return n;
};
const svg = (d, cls) => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 24 24"); if (cls) s.setAttribute("class", cls); s.innerHTML = d; return s; };
const words = t => (t.match(/[\p{L}\p{N}]+(?:[-'’][\p{L}\p{N}]+)*/gu) || []).length;
const pct = v => Math.round(v * 100) + "%";
// keep number ranges like 9–12 on one line
const rich = t => t.split(/(\d+(?:[.,:]\d+)?\s?[–-]\s?\d+(?:[.,:]\d+)?)/).map((p, i) => i % 2 ? el("span", { class: "nw" }, p) : p);
// `code` spans in generated text
const inl = t => String(t).split("`").map((p, i) => i % 2 ? el("code", {}, p) : p);
const cache = {};
const get = p => cache[p] || (cache[p] = fetch(p).then(r => { if (!r.ok) throw new Error(p + " " + r.status); return r.json(); }));

// Easy Finnish answer -> paragraphs and numbered lists
function renderEasy(text) {
  const box = el("div", { class: "easy", lang: "fi" });
  let ol = null;
  for (const raw of text.split(/\n+/)) {
    const line = raw.trim(); if (!line) continue;
    const m = line.match(/^(\d+)[.)]\s+(.*)$/);
    if (m) { if (!ol) { ol = el("ol"); box.append(ol); } ol.append(el("li", {}, rich(m[2]))); }
    else { ol = null; box.append(el("p", {}, rich(line.replace(/^[-•]\s+/, "")))); }
  }
  return box;
}

/* ---------- examples ---------- */
let EX = null, idx = 0, mode = "easy";
function showExample(i, push = true) {
  if (!EX) return;
  idx = (i + EX.length) % EX.length;
  const x = EX[idx];
  $("#ex-meta").textContent = [x.service, x.org, x.area].filter(Boolean).join(" · ");
  $("#ex-q").textContent = x.q_fi; $("#ex-q").lang = "fi";
  $("#ex-qen").textContent = x.q_en;
  $("#pos").textContent = (idx + 1) + " / " + EX.length;
  $("#n-easy").textContent = words(x.easy) + " words";
  $("#n-off").textContent = words(x.official) + " words";
  renderAnswer(false);
  const f = $("#facts"); f.replaceChildren();
  if (x.facts && x.facts.length) {
    const kept = x.facts.filter(y => y.kept).length;
    f.append(el("h2", {}, `Keeps ${kept} of ${x.facts.length} key facts`),
      el("p", { class: "sub" }, "Facts listed from the official text before the answer existed; kept or missed as judged blind by Claude Opus."),
      el("ul", {}, x.facts.map(y => el("li", { class: y.kept ? "" : "miss" },
        y.kept ? svg('<circle cx="12" cy="12" r="10" fill="#f5b841"/><path d="M7.5 12.5l3 3 6-6.5" fill="none" stroke="#141516" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
               : svg('<circle cx="12" cy="12" r="9.2" fill="none" stroke="#8d8a83" stroke-width="1.6"/>'),
        el("span", {}, y.en)))));
  }
  $("#src").replaceChildren("Official text from the ", el("a", { href: x.url, rel: "noopener" }, "Suomi.fi Service Catalogue"), ` (CC0), row ${x.id}.`);
  if (push) history.replaceState(null, "", "#/e/" + x.id);
}
function renderAnswer(animate = true) {
  const x = EX[idx], a = $("#ans");
  const paint = () => {
    a.replaceChildren(mode === "easy" ? renderEasy(x.easy) : el("div", { class: "official", lang: "fi" }, x.official.split(/\n+/).map(t => t.trim()).filter(Boolean).map(t => el("p", {}, rich(t)))));
    $("#en").textContent = x.easy_en; $("#gloss").hidden = mode !== "easy";
    a.classList.remove("swap");
  };
  $("#t-easy").setAttribute("aria-pressed", mode === "easy");
  $("#t-off").setAttribute("aria-pressed", mode === "official");
  if (!animate || matchMedia("(prefers-reduced-motion: reduce)").matches) return paint();
  a.classList.add("swap"); setTimeout(paint, 180);
}
$("#t-easy").onclick = () => { if (mode !== "easy") { mode = "easy"; renderAnswer(); } };
$("#t-off").onclick = () => { if (mode !== "official") { mode = "official"; renderAnswer(); } };
$("#prev").onclick = () => showExample(idx - 1);
$("#next").onclick = () => showExample(idx + 1);
$("#rand").onclick = () => showExample(Math.floor(Math.random() * EX.length));
document.addEventListener("keydown", e => {
  if (current !== "ex" || e.target.closest("input,textarea") || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === "ArrowRight") showExample(idx + 1); else if (e.key === "ArrowLeft") showExample(idx - 1);
});
async function loadExamples(wantId) {
  if (!EX) {
    try {
      const first = await get("/data/first.json");
      if (!EX) { EX = [first]; showExample(0, false); }
      EX = await get("/data/examples.json");
    } catch (e) { $("#ans").replaceChildren(el("p", { class: "err" }, "Could not load the examples. Reload the page to try again.")); return; }
  }
  const i = wantId ? EX.findIndex(x => x.id === wantId) : -1;
  showExample(i >= 0 ? i : idx, false);
}

/* ---------- ask ---------- */
let SVC = null, picked = null, busy = false;
const norm = s => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
async function loadServices() {
  if (SVC) return;
  try { SVC = (await get("/data/services.json")).map(s => ({ ...s, k: norm(s.s + " " + s.o + " " + s.a) })); const n = document.getElementById("svc-n"); if (n) n.textContent = SVC.length.toLocaleString("en"); }
  catch { $("#ask-err").textContent = "Could not load the service list. Reload the page to try again."; }
}
function search(q) {
  const list = $("#svc-list"); list.replaceChildren();
  if (!SVC || q.trim().length < 2) return;
  const terms = norm(q).split(/\s+/).filter(Boolean);
  const score = s => { const nm = norm(s.s), or = norm(s.o); return terms.reduce((a, t) => a + (nm.startsWith(t) ? 4 : nm.includes(t) ? 3 : or.includes(t) ? 2 : 0), 0); };
  const hits = SVC.filter(s => terms.every(t => s.k.includes(t))).map(s => [score(s), s]).sort((a, b) => b[0] - a[0]).slice(0, 6).map(x => x[1]);
  if (!hits.length) { list.append(el("li", { class: "note" }, "No service matches. Try a shorter word.")); return; }
  for (const s of hits) list.append(el("li", { role: "option" }, el("button", { type: "button", onclick: () => pick(s) },
    el("span", { class: "nm", lang: "fi" }, s.s), el("span", { class: "or" }, s.o + " · " + s.a))));
}
function pick(s) {
  picked = s; $("#svc-list").replaceChildren(); $("#svc").value = ""; $("#svc").hidden = true;
  $("#picked").replaceChildren(el("div", { class: "picked" },
    el("div", {}, el("div", { class: "nm", lang: "fi" }, s.s), el("div", { class: "or" }, s.o + " · " + s.a)),
    el("button", { type: "button", onclick: unpick }, "Change")));
  $("#q").placeholder = s.q || "Kirjoita kysymys";
  $("#q").value = ""; $("#q").focus(); updateAsk();
}
function unpick() { picked = null; $("#picked").replaceChildren(); $("#svc").hidden = false; $("#svc").focus(); $("#q").placeholder = "Choose a service first"; updateAsk(); }
const TRY = [["r0213", "I moved to Finland. Do I need to change my driving licence?"], ["r0152", "Voinko saada apua Kelan asioissa kirjastossa?"], ["r0613", "Can I get help paying my rent?"]];
async function renderTries() {
  const box = $("#tries"); if (!box || box.childElementCount) return;
  await loadServices(); if (!SVC) return;
  const items = TRY.map(([id, q]) => [SVC.find(s => s.id === id), q]).filter(x => x[0]);
  if (!items.length) return;
  box.append(el("span", { class: "tries-l" }, "Try"), ...items.map(([s, q]) => el("button", { type: "button", class: "chip", onclick: () => { pick(s); $("#q").value = q; } }, el("span", { lang: /[äö]|Voinko/.test(q) ? "fi" : "en" }, q))));
}
function updateAsk() { $("#ask").disabled = busy || !picked; }
$("#svc").addEventListener("input", e => search(e.target.value));
$("#svc").addEventListener("focus", loadServices);
$("#ask").onclick = async () => {
  if (busy || !picked) return;
  const q = $("#q").value.trim() || picked.q || "";
  $("#ask-err").textContent = "";
  if (q.length < 3) { $("#ask-err").textContent = "Write a question first."; $("#q").focus(); return; }
  busy = true; updateAsk();
  $("#ask").replaceChildren(el("span", { class: "spin", "aria-hidden": "true" }), "Asking…");
  const out = $("#ask-out"); out.replaceChildren(el("div", { class: "out" }, el("p", { class: "note" }, "Reading the official text…")));
  try {
    const r = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ row_id: picked.id, question: q }) });
    const j = await r.json();
    if (!r.ok) throw new Error(j.error || "The request failed.");
    const box = el("div", { class: "out" }, el("p", { class: "cap" }, j.cached ? "Saved answer from the dataset" : "Live answer · " + j.model + " on Adaption"));
    if (j.cached) box.append(el("p", { class: "note" }, j.reason + " Here is the dataset's answer to its own question for this service: “", el("span", { lang: "fi" }, j.question), "”"));
    box.append(el("div", { class: "ans" }, renderEasy(j.answer)));
    if (!j.cached) box.append(el("p", { class: "note" }, "Written only from the official text. Check important details with " + picked.o + "."));
    out.replaceChildren(box);
  } catch (e) {
    out.replaceChildren(); $("#ask-err").textContent = (e.message || "The request failed.") + " Try again in a moment.";
  } finally { busy = false; $("#ask").replaceChildren("Ask"); updateAsk(); }
};

/* ---------- results ---------- */
async function loadResults() {
  const v = $("#v-results");
  if (v.dataset.done) return;
  let N;
  try { N = await get("/data/numbers.json"); } catch { v.replaceChildren(el("p", { class: "err" }, "Could not load the results. Reload the page to try again.")); return; }
  const head = el("h1", { class: "big" }, N.headline.map(s => s.em ? el("em", {}, s.em) : s.t));
  const cols = N.columns;
  const table = el("table", {},
    el("thead", {}, el("tr", {}, el("th", {}, "System"), cols.map(c => el("th", { class: "num" }, c.label, c.hint ? el("span", { class: "th-h" }, c.hint) : null)))),
    el("tbody", {}, N.systems.map(s => el("tr", { class: s.ours ? "ours" : "" },
      el("td", {}, el("span", { class: "sys" }, s.label), el("span", { class: "desc" }, s.desc)),
      cols.map(c => {
        const m = s.m[c.key]; if (!m) return el("td", { class: "num" }, "–");
        const val = c.fmt === "pct" ? pct(m.v) : c.fmt === "int" ? String(Math.round(m.v)) : m.v.toFixed(1);
        return el("td", { class: "num", "data-l": c.label + (c.hint ? " (" + c.hint + ")" : "") }, val, m.lo != null ? el("span", { class: "ci" }, c.fmt === "pct" ? pct(m.lo) + "–" + pct(m.hi) : m.lo.toFixed(1) + "–" + m.hi.toFixed(1)) : null,
          c.bar ? el("div", { class: "bar" }, el("i", { style: "width:" + Math.max(2, Math.round((c.fmt === "pct" ? m.v : m.v / c.max) * 100)) + "%" })) : null);
      })))));
  const prose = el("div", { class: "prose" }, N.method.map(b => b.h ? el("h2", {}, b.h) : b.ul ? el("ul", {}, b.ul.map(t => el("li", {}, t))) : el("p", {}, b.p)));
  v.replaceChildren(head, el("p", { class: "lede" }, N.subhead), el("div", { class: "table-wrap" }, table),
    el("p", { class: "note" }, N.table_note), prose);
  v.dataset.done = 1;
}

/* ---------- data ---------- */
async function loadData() {
  const v = $("#v-data");
  if (v.dataset.done) return;
  let M;
  try { M = await get("/data/manifest.json"); } catch { v.replaceChildren(el("p", { class: "err" }, "Could not load the dataset list. Reload the page to try again.")); return; }
  const kb = b => b > 1e6 ? (b / 1e6).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1e3)) + " kB";
  v.replaceChildren(el("div", { class: "narrow" },
    el("h1", { class: "h1" }, M.title), el("p", { class: "lede" }, M.summary),
    el("ul", { class: "dl" }, M.files.map(f => el("li", {}, el("div", {}, el("a", { href: f.path, download: "" }, f.name), el("div", { class: "note" }, f.desc)), el("span", { class: "meta" }, (f.rows ? f.rows.toLocaleString("en") + " rows · " : "") + kb(f.bytes))))),
    el("div", { class: "prose" }, M.card.map(b => b.h ? el("h2", {}, b.h) : b.ul ? el("ul", {}, b.ul.map(t => el("li", {}, inl(t)))) : b.pre ? el("pre", {}, b.pre) : el("p", {}, inl(b.p))))));
  v.dataset.done = 1;
}

/* ---------- router ---------- */
let current = "ex";
function route() {
  const h = location.hash.replace(/^#\/?/, "");
  const [p, arg] = h.split("/");
  current = p === "ask" ? "ask" : p === "results" ? "results" : p === "data" ? "data" : "ex";
  for (const s of ["ex", "ask", "results", "data"]) $("#v-" + s).hidden = s !== current;
  document.querySelectorAll(".nav a").forEach(a => a.getAttribute("data-v") === current ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  if (current === "ex") loadExamples(p === "e" ? arg : null);
  if (current === "ask") { loadServices(); renderTries(); }
  if (current === "results") loadResults();
  if (current === "data") loadData();
  if (current !== "ex") window.scrollTo(0, 0);
}
addEventListener("hashchange", route);
route();
