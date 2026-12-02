"""Retrieval-only baseline for the live assistant: Adaption file_search (hybrid) over the same catalogue dataset, one search
with the question exactly as asked, top result. No model chooses or rewrites anything.
Usage: python3 scripts/eval_search_only.py ROWS_JSONL DATASET_ID OUT_JSONL"""
import json, sys, os, re, time, threading, concurrent.futures as cf
from adaption import Adaption
rows_p, ds, out = sys.argv[1:4]
c = Adaption(timeout=120, max_retries=0)
norm = lambda s: re.sub(r"\s+", " ", (s or "").strip().lower())
rows = [r for r in map(json.loads, open(rows_p)) if r["split"] == "eval"]
done = {json.loads(l)["row_id"] for l in open(out)} if os.path.exists(out) else set()
INS = "Call the file_search tool exactly once. Use the user's message, copied exactly as written, as the only query. Then reply with the word OK."
lock = threading.Lock(); f = open(out, "a")
def one(r):
    rec = {"row_id": r["row_id"], "q": r["question_fi"]}
    for att in range(4):
        try:
            d = c.responses.create(model="deepseek-v4-flash", input=r["question_fi"], instructions=INS, temperature=0, max_output_tokens=2000, max_tool_calls=1,
                                   tools=[{"type": "file_search", "dataset_ids": [ds], "search_mode": "hybrid"}]).model_dump()
            calls = [it for it in d.get("output", []) if it.get("type") == "file_search_call"]
            res = (calls[0].get("results") or []) if calls else []
            m = dict(l.split(": ", 1) for l in (res[0].get("text", "") if res else "").split("\ntext:")[0].split("\n") if ": " in l)
            rec.update(query=(calls[0].get("queries") or [None])[0] if calls else None, picked=m.get("service", ""), picked_org=m.get("organisation", ""),
                       correct=norm(m.get("service")) == norm(r["service_name"]) and norm(m.get("organisation")) == norm(r["organisation"]))
            rec["verbatim"] = norm(rec["query"]) == norm(r["question_fi"])
            break
        except Exception as e:
            rec["err"] = str(e)[:200]; time.sleep(61 if "429" in str(e) else 5)
    with lock: f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
with cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "2"))) as ex: list(ex.map(one, [r for r in rows if r["row_id"] not in done]))
f.close()
R = [json.loads(l) for l in open(out)]
print(json.dumps({"n": len(R), "correct": sum(bool(x.get("correct")) for x in R) / len(R), "verbatim": sum(bool(x.get("verbatim")) for x in R) / len(R)}))
