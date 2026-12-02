"""Summarise the live-assistant eval (scripts/eval_assistant.py) against naive search over the same catalogue.
Exact match: the assistant names the very service the question was written from (strict: a fitting service of another
provider counts as a miss). Baselines: BM25 on words (recorded by eval_assistant.py) and BM25 on Finnish Snowball stems.
Fits (if judge files are given): both blind judges (scripts/judge_assistant.py) say the named service is a right place
for this person; no pick counts as no.
SEARCH_ONLY env: output of scripts/eval_search_only.py (exact-match baseline); judge files with a search_only key add it to fits.
Usage: python3 scripts/assistant_metrics.py ROWS_JSONL CATALOGUE_CSV EVAL_JSONL DATASET_ID OUT_JSON [JUDGE_JSONL ...]"""
import json, sys, os, re, random, statistics as st
sys.path.insert(0, os.path.dirname(__file__))
from catsearch import BM25
rows_p, cat_p, ev_p, ds, out = sys.argv[1:6]; jfiles = sys.argv[6:]
rows = {r["row_id"]: r for r in map(json.loads, open(rows_p)) if r["split"] == "eval"}
E = [e for e in map(json.loads, open(ev_p)) if "correct" in e and e["row_id"] in rows]
S = BM25(cat_p)
norm = lambda s: re.sub(r"\s+", " ", (s or "").strip().lower())
def hit(r, d): return d["service_id"] == r["service_id"] or (norm(d["service"]) == norm(r["service_name"]) and norm(d["organisation"]) == norm(r["organisation"]))
for e in E:
    r = rows[e["row_id"]]; top = S.search(e["q"], 3)
    e["stem_top1"] = bool(top) and hit(r, top[0]); e["stem_top3"] = any(hit(r, d) for d in top)
random.seed(7)
def ci(vals, B=2000):
    n = len(vals); bs = sorted(st.mean(random.choices(vals, k=n)) for _ in range(B))
    return {"v": st.mean(vals), "lo": bs[int(.025 * B)], "hi": bs[int(.975 * B) - 1]}
col = lambda k, src=None: [float(bool((src or {}).get(e["row_id"], e).get(k))) for e in E]
base = {"bm25_top1": "BM25 on words, top result", "stem_top1": "BM25 on Finnish stems, top result",
        "bm25_top3": "BM25 on words, any of top 3", "stem_top3": "BM25 on Finnish stems, any of top 3"}
best = max(("bm25_top1", "stem_top1"), key=lambda k: st.mean(col(k)))
res = {"model": os.environ.get("MODEL", "deepseek-v4-flash"), "n": len(E), "lang": sorted({e["lang"] for e in E}), "catalogue_services": S.N, "dataset_id": ds,
       "exact": {"assistant": ci(col("correct")), "in_search_results": ci(col("in_results")),
                 "baselines": {k: dict(ci(col(k)), label=v) for k, v in base.items()}, "best_baseline": best,
                 "diff_vs_best": ci([a - b for a, b in zip(col("correct"), col(best))])},
       "not_found": st.mean(float(norm(e.get("picked")) in ("ei löytynyt", "")) for e in E),
       "seconds_median": st.median(e["seconds"] for e in E if e.get("seconds")),
       "searches_mean": st.mean(e.get("searches", 0) for e in E)}
if jfiles:
    J = {}
    for p in jfiles:
        for x in map(json.loads, open(p)): J.setdefault(x["judge"], {})[x["row_id"]] = x
    ids = [e["row_id"] for e in E if all(e["row_id"] in J[j] for j in J)]
    both = lambda k: [float(all(J[j][i][k] for j in J)) for i in ids]
    res["fits"] = {"judges": sorted(J), "n": len(ids), "assistant": ci(both("assistant")), "bm25_stem_top1": ci(both("bm25")),
                   "written_from_service": ci(both("gold")), "diff_vs_bm25": ci([a - b for a, b in zip(both("assistant"), both("bm25"))]),
                   "by_judge": {j: {k: st.mean(float(bool(J[j][i][k])) for i in ids) for k in ("assistant", "bm25", "gold") + (("search_only",) if all("search_only" in J[j][i] for j in J for i in ids) else ())} for j in J}}
    if ids and all("search_only" in J[j][i] for j in J for i in ids):  # Adaption file_search alone: one search with the question as asked, top result
        res["fits"]["search_only"] = ci(both("search_only")); res["fits"]["diff_vs_search_only"] = ci([a - b for a, b in zip(both("assistant"), both("search_only"))])
if os.environ.get("SEARCH_ONLY"):
    SO = {x["row_id"]: x for x in map(json.loads, open(os.environ["SEARCH_ONLY"]))}
    res["exact"]["baselines"]["search_only"] = dict(ci([float(bool(SO.get(e["row_id"], {}).get("correct"))) for e in E]), label="Adaption file search alone, question as asked, top result")
json.dump(res, open(out, "w"), indent=1, ensure_ascii=False)
print(json.dumps(res)[:1500])
