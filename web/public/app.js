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
  if (push) history.pushState(null, "", "#/e/" + x.id);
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
  if (wantId && i < 0) history.replaceState(null, "", "#/e/" + EX[idx].id); // unknown id: show where we are, not a wrong id
}

/* ---------- ask ---------- */
let busy = false;
/* Ask page in Finnish or English (the answers are always Easy Finnish) */
const L = {
  en: { h: "Ask about any Finnish public service", lede: n => "Ask in Finnish or English. Adaption's file search looks through " + n + " services in the Suomi.fi Service Catalogue and picks the one that fits. A model on Adaption then answers in Easy Finnish, using only that service's official text and the rules this dataset was built with.",
        label: "Your question", ph: "For example: Miten haen lapsilisää?", ask: "Ask", asking: "Asking…", tryL: "Try", empty: "Write a question first.", wait: "Searching the catalogue and writing the answer. This usually takes 10–20 seconds.",
        saved: "Saved answer from an earlier live run", live: "Live answer", none: "No service in the catalogue fits this question well enough. Try other words, or name the town or the benefit.",
        found: "Service found", inData: ["This service is also in the Helppo dataset: ", "see its checked answer", "."], checkWith: o => "Written only from this service's official text on Suomi.fi. Not checked by a person: check important details with " + (o || "the organisation") + ".",
        official: "Official text the answer used", how: n => "How Adaption found it (" + n + (n > 1 ? " searches)" : " search)"), howNone: n => "How Adaption searched (" + n + (n > 1 ? " searches)" : " search)"), net: "Could not reach the server. Check your connection and try again.", fail: "The request failed. Try again in a moment." },
  fi: { h: "Kysy julkisista palveluista", lede: n => "Kysy suomeksi tai englanniksi. Haku etsii sinulle sopivan palvelun Suomi.fi-palveluista. Palveluja on " + n + ". Vastaus on selkosuomea. Vastaus kertoo vain sen, mitä palvelun virallinen teksti sanoo.",
        label: "Sinun kysymyksesi", ph: "Esimerkiksi: Miten haen lapsilisää?", ask: "Kysy", asking: "Haetaan…", tryL: "Kokeile", empty: "Kirjoita ensin kysymys.", wait: "Haetaan palvelua ja kirjoitetaan vastausta. Tämä kestää yleensä 10–20 sekuntia.",
        saved: "Tallennettu vastaus aiemmasta hausta", live: "Vastaus juuri nyt", none: "Sopivaa palvelua ei löytynyt. Kokeile muita sanoja. Voit myös kertoa kunnan tai tuen nimen.",
        found: "Löytyi palvelu", inData: ["Tämä palvelu on myös Helppo-aineistossa: ", "katso tarkistettu vastaus", "."], checkWith: o => "Vastaus on kirjoitettu vain tämän palvelun virallisesta tekstistä Suomi.fi-sivulla. Ihminen ei ole tarkistanut vastausta. Tarkista tärkeät asiat: " + (o || "palvelun järjestäjä") + ".",
        official: "Virallinen teksti, josta vastaus on kirjoitettu", how: n => "Näin Adaption löysi palvelun (" + n + (n > 1 ? " hakua)" : " haku)"), howNone: n => "Näin Adaption haki (" + n + (n > 1 ? " hakua)" : " haku)"), net: "Yhteys palvelimeen ei toimi. Tarkista yhteys ja yritä uudelleen.", fail: "Pyyntö ei onnistunut. Yritä hetken päästä uudelleen." }
};
let lang = (() => { try { const s = localStorage.getItem("helppo-lang"); if (s === "fi" || s === "en") return s; } catch {} return /^fi\b/i.test(navigator.language || "") ? "fi" : "en"; })();
const T = () => L[lang];
let svcN = null;
function applyLang() {
  const t = T(), v = $("#v-ask"); if (!v) return;
  if (svcN === null) svcN = ($("#svc-n") || {}).textContent || "25,744";
  const n = lang === "fi" ? svcN.replace(/,/g, "\u00a0") : svcN;
  v.setAttribute("lang", lang);
  $("#ask-h").textContent = t.h; $("#ask-lede").replaceChildren(t.lede(n)); $("#q-l").textContent = t.label; $("#q").placeholder = t.ph;
  if (!busy) $("#ask").replaceChildren(t.ask);
  const tl = $("#tries .tries-l"); if (tl) tl.textContent = t.tryL;
  v.querySelectorAll(".lang-sw button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
}
document.querySelectorAll("#v-ask .lang-sw button").forEach(b => b.onclick = () => {
  if (b.dataset.lang === lang) return; lang = b.dataset.lang; try { localStorage.setItem("helppo-lang", lang); } catch {}
  applyLang(); $("#ask-err").textContent = "";
  if ($("#ask-out").children.length && !busy) { try { const last = JSON.parse(sessionStorage.getItem("helppo-last") || "null"); if (last && last.j) doAsk(last); } catch {} }
});
const TRY = ["I moved to Finland. Do I need to change my driving licence?", "Miten haen lapsilisää?", "Mistä saan apua velkoihin?"];
function renderTries() {
  const box = $("#tries"); if (!box || box.childElementCount) return;
  box.append(el("span", { class: "tries-l" }, T().tryL), ...TRY.map(q => el("button", { type: "button", class: "chip", onclick: () => { $("#q").value = q; count(); doAsk(); } }, el("span", { lang: /[äö]/.test(q) ? "fi" : "en" }, q))));
}
const count = () => { $("#count").textContent = $("#q").value.length + " / 300"; };
$("#q").addEventListener("input", count);
$("#q").addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); doAsk(); } });
$("#ask").onclick = () => doAsk();
function serviceCard(s) {
  const meta = [s.organisation, s.area].filter(Boolean).join(" · ");
  return el("div", { class: "svc" },
    el("p", { class: "cap" }, T().found),
    el("p", { class: "nm", lang: "fi" }, s.url ? el("a", { href: s.url, rel: "noopener", target: "_blank" }, s.service) : s.service),
    meta ? el("p", { class: "or", lang: "fi" }, meta) : null,
    s.helppo_row ? el("p", { class: "note" }, T().inData[0], el("a", { href: "#/e/" + s.helppo_row }, T().inData[1]), T().inData[2]) : null);
}
function howFound(searches, hit = true) {
  if (!searches || !searches.length) return null;
  const found = f => el("li", { lang: "fi" }, f.service, el("span", { class: "or" }, " · " + [f.organisation, f.area].filter(Boolean).join(" · ")));
  const step = s => el("li", {}, el("span", { class: "qy", lang: "fi" }, "“" + (s.queries || []).join(", ") + "”"), el("ul", {}, (s.found || []).map(found)));
  return el("details", { class: "how" }, el("summary", {}, svg('<path d="M9 5l7 7-7 7"/>'), (hit ? T().how : T().howNone)(searches.length)), el("ol", {}, searches.map(step)));
}
async function doAsk(pre) {
  if (busy) return;
  const q = pre ? pre.q : $("#q").value.trim();
  if (pre) { $("#q").value = q; count(); }
  $("#ask-err").textContent = "";
  if (q.length < 3) { $("#ask-err").textContent = T().empty; $("#q").focus(); return; }
  busy = true; $("#ask").disabled = true;
  $("#ask").replaceChildren(el("span", { class: "spin", "aria-hidden": "true" }), T().asking);
  const out = $("#ask-out"); out.replaceChildren(el("div", { class: "out" }, el("p", { class: "note" }, T().wait)));
  try {
    let j;
    if (pre) j = pre.j;
    else {
      const r = await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: q }) });
      j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error((lang === "en" && j.error) || T().fail);
      try { sessionStorage.setItem("helppo-last", JSON.stringify({ q, j })); } catch {}
    }
    const box = el("div", { class: "out" });
    box.append(el("p", { class: "cap" }, j.cached ? T().saved + (j.at ? " (" + j.at + ")" : "") : T().live + " · " + j.model + " · Adaption · " + j.seconds + " s"));
    if (j.cached && j.reason) box.append(el("p", { class: "note" }, j.reason));
    if (!j.service) {
      box.append(el("p", {}, T().none));
    } else {
      box.append(serviceCard(j.service), el("div", { class: "ans" }, renderEasy(j.answer)));
      box.append(el("p", { class: "note" }, T().checkWith(j.service.organisation)));
      if (j.service.text) box.append(el("details", { class: "how" }, el("summary", {}, svg('<path d="M9 5l7 7-7 7"/>'), T().official), el("div", { class: "official", lang: "fi" }, j.service.text.split(/\n+/).map(t => t.trim()).filter(Boolean).map(t => el("p", {}, rich(t))))));
    }
    const h = howFound(j.searches, !!j.service); if (h) box.append(h);
    out.replaceChildren(box);
  } catch (e) {
    out.replaceChildren(); $("#ask-err").textContent = e instanceof TypeError ? T().net : e.message || T().fail;
  } finally { busy = false; $("#ask").disabled = false; $("#ask").replaceChildren(T().ask); }
}

/* ---------- results ---------- */
async function loadResults() {
  const v = $("#v-results");
  if (v.dataset.done) return;
  let N;
  try { N = await get("/data/numbers.json"); } catch { v.replaceChildren(el("p", { class: "err" }, "Could not load the results. Reload the page to try again.")); return; }
  const head = el("h1", { class: "big" }, N.headline.map(s => s.em ? el("em", {}, s.em) : s.t));
  const mkTable = (cols, systems) => el("table", {},
    el("thead", {}, el("tr", {}, el("th", {}, "System"), cols.map(c => el("th", { class: "num" }, c.label, c.hint ? el("span", { class: "th-h" }, c.hint) : null)))),
    el("tbody", {}, systems.map(s => el("tr", { class: s.ours ? "ours" : "" },
      el("td", {}, el("span", { class: "sys" }, s.label), el("span", { class: "desc" }, s.desc)),
      cols.map(c => {
        const m = s.m[c.key]; if (!m) return el("td", { class: "num" }, "–");
        const val = c.fmt === "pct" ? pct(m.v) : c.fmt === "int" ? String(Math.round(m.v)) : m.v.toFixed(1);
        return el("td", { class: "num", "data-l": c.label + (c.hint ? " (" + c.hint + ")" : "") }, val, m.lo != null ? el("span", { class: "ci" }, c.fmt === "pct" ? pct(m.lo) + "–" + pct(m.hi) : m.lo.toFixed(1) + "–" + m.hi.toFixed(1)) : null,
          c.bar ? el("div", { class: "bar" }, el("i", { style: "width:" + Math.max(2, Math.round((c.fmt === "pct" ? m.v : m.v / c.max) * 100)) + "%" })) : null);
      })))));
  const table = mkTable(N.columns, N.systems);
  const extra = (N.tables || []).flatMap(t => [el("h2", { class: "t2" }, t.title), el("div", { class: "table-wrap" }, mkTable(t.columns, t.systems)), el("p", { class: "note" }, t.note)]);
  const prose = el("div", { class: "prose" }, N.method.map(b => b.h ? el("h2", {}, b.h) : b.ul ? el("ul", {}, b.ul.map(t => el("li", {}, t))) : el("p", {}, b.p)));
  v.replaceChildren(head, el("p", { class: "lede" }, N.subhead), el("div", { class: "table-wrap" }, table),
    el("p", { class: "note" }, N.table_note), ...extra, prose);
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
  if (current === "ask") {
    renderTries(); applyLang();
    if (!$("#ask-out").children.length) { try { const last = JSON.parse(sessionStorage.getItem("helppo-last") || "null"); if (last && last.j) doAsk(last); } catch {} } // reload or Back keeps the last answer
  }
  if (current === "results") loadResults();
  if (current === "data") loadData();
  if (current !== "ex") window.scrollTo(0, 0);
}
addEventListener("hashchange", route);
route();
$("#q").addEventListener("input", () => { if ($("#ask-err").textContent) $("#ask-err").textContent = ""; });
