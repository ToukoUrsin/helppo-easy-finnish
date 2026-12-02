"""Measure the live assistant's retrieval on held-out questions: does Adaption file_search + the model pick the
service the question was written about, out of the whole catalogue? Uses the same instructions as web/server.ts.
Also scores a naive baseline: BM25 over the same catalogue text, top 1.
Usage: python3 scripts/eval_assistant.py ROWS_JSONL CATALOGUE_CSV LIVE_JSON CATALOGUE_DATASET_ID OUT_JSONL [lang=fi|en] [model]"""
import json, sys, os, re, csv, time, math, collections
from adaption import Adaption
rows_p, cat_p, live_p, ds, out = sys.argv[1:6]
lang = sys.argv[6] if len(sys.argv) > 6 else "fi"; model = sys.argv[7] if len(sys.argv) > 7 else "deepseek-v4-flash"
c = Adaption(timeout=120, max_retries=0)
web = os.path.join(os.path.dirname(__file__), "..", "web")
INS = open(os.path.join(web, "blueprint.txt")).read() + "\n\n" + open(os.path.join(web, "assistant.txt")).read()
norm = lambda s: re.sub(r"\s+", " ", (s or "").strip().lower())
rows = [json.loads(l) for l in open(rows_p)]
rows = [r for r in rows if r["split"] == "eval"]
csv.field_size_limit(10**9)
cat = list(csv.DictReader(open(cat_p)))
# naive baseline: BM25 over service name + organisation + area + text, query = the question
tok = lambda s: re.findall(r"\w+", s.lower())
docs = [tok(" ".join([d["service"], d["service_en"], d["organisation"], d["area"], d["text"]])) for d in cat]
df = collections.Counter(w for d in docs for w in set(d)); N = len(docs); avg = sum(map(len, docs)) / N
tfs = [collections.Counter(d) for d in docs]
inv = collections.defaultdict(list)
for i, tf in enumerate(tfs):
    for w in tf: inv[w].append(i)
def bm25(q, k1=1.5, b=0.75):
    sc = collections.Counter()
    for w in set(tok(q)):
        if w not in df: continue
        idf = math.log(1 + (N - df[w] + .5) / (df[w] + .5))
        for i in inv[w]:
            f = tfs[i][w]; sc[i] += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(docs[i]) / avg))
    return [cat[i] for i, _ in sc.most_common(3)]
done = set()
if os.path.exists(out): done = {json.loads(l)["row_id"] for l in open(out)}
def same(r, name, org): return norm(name) == norm(r["service_name"]) and norm(org) == norm(r["organisation"])
import threading, concurrent.futures as cf
lock = threading.Lock()
f = open(out, "a")
def one(r):
    if True:
        q = r["question_fi"] if lang == "fi" else r["question_en"]
        top = bm25(q)
        rec = {"row_id": r["row_id"], "lang": lang, "q": q, "bm25_top1": same(r, top[0]["service"], top[0]["organisation"]) or top[0]["service_id"] == r["service_id"],
               "bm25_top3": any(same(r, d["service"], d["organisation"]) or d["service_id"] == r["service_id"] for d in top)}
        for att in range(4):
            try:
                t = time.time()
                resp = c.responses.create(model=model, input=q, instructions=INS, temperature=0.2, max_output_tokens=8000, max_tool_calls=3,
                                          tools=[{"type": "file_search", "dataset_ids": [ds], "search_mode": "hybrid"}])
                d = resp.model_dump(); found = []
                for it in d.get("output", []):
                    if it.get("type") == "file_search_call":
                        for x in it.get("results") or []:
                            m = dict(l.split(": ", 1) for l in x.get("text", "").split("\ntext:")[0].split("\n") if ": " in l)
                            found.append((m.get("service", ""), m.get("organisation", "")))
                txt = d.get("output_text") or ""
                m = re.search(r"PALVELU:?\**\s*(.+)", txt)
                name, org = ((m.group(1).split("|") + [""])[:2]) if m else ("", "")
                rec.update(seconds=round(time.time() - t, 1), picked=name.strip(), picked_org=org.strip(), searches=len([1 for it in d.get("output", []) if it.get("type") == "file_search_call"]),
                           in_results=any(same(r, a, b) for a, b in found), correct=same(r, name.strip(), org.strip()), answer=txt)
                break
            except Exception as e:
                rec["err"] = str(e)[:200]
                time.sleep(61 if "429" in str(e) else 5)
        with lock: f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
with cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "1"))) as ex: list(ex.map(one, [r for r in rows if r["row_id"] not in done]))
f.close()
R = [json.loads(l) for l in open(out)]
k = lambda key: sum(bool(x.get(key)) for x in R) / len(R)
print(json.dumps({"n": len(R), "assistant_correct": k("correct"), "in_results": k("in_results"), "bm25_top1": k("bm25_top1"), "bm25_top3": k("bm25_top3"), "errors": sum("err" in x and "correct" not in x for x in R)}))
