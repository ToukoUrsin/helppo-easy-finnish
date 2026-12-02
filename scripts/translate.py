"""English gloss of the final Easy Finnish answers (for non-Finnish readers of the demo and the dataset).
Claude Opus 5.5 via the seat pool, batches of 8, resumable.
Usage: python3 scripts/translate.py ANSWERS_JSONL OUT_JSONL"""
import json, sys, os, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(__file__))
from llm import ask_json
src, out = sys.argv[1], sys.argv[2]
rows = [json.loads(l) for l in open(src)]
done = set()
if os.path.exists(out): done = {json.loads(l)["row_id"] for l in open(out)}
todo = [r for r in rows if r["row_id"] not in done]
P = """Translate each Easy Finnish answer below into plain English. Keep the structure (line breaks, numbered steps) and the simple style; translate faithfully, add nothing, explain nothing. Keep Finnish proper names (organisations, places, services) as they are.
Return only a JSON array of {"row_id": ..., "en": ...} in the same order.

"""
def work(b):
    body = "\n\n".join(f"### row_id={r['row_id']}\n{r['answer']}" for r in b)
    return [x for x in ask_json(P + body, model="claude-opus-5-5", max_tokens=6000) if isinstance(x, dict) and x.get("row_id") and x.get("en")]
batches = [todo[i:i + 8] for i in range(0, len(todo), 8)]
with open(out, "a") as f, cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "10"))) as ex:
    for k, fu in enumerate(cf.as_completed([ex.submit(work, b) for b in batches])):
        try:
            for x in fu.result(): f.write(json.dumps({"row_id": x["row_id"], "en": x["en"]}, ensure_ascii=False) + "\n")
            f.flush()
        except Exception as e: print("batch failed", e, flush=True)
        if k % 20 == 0: print("batches", k, "/", len(batches), flush=True)
print("done")
