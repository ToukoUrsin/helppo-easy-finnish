"""Naive baselines without Adaptive Data: the same hosted model answers each question from the official text.
plain     = one-line instruction "answer in Easy Finnish from this text"
blueprint = the same Easy Finnish blueprint used in the v2 Adaption run, as a system prompt (strongest naive baseline)
Usage: python3 scripts/baseline.py ROWS_JSONL OUT_JSONL MODE [MODEL=gemma-4-31b-it] [SPLIT=eval]"""
import json, sys, os, time, concurrent.futures as cf
from adaption import Adaption
c = Adaption()
src, out, mode = sys.argv[1], sys.argv[2], sys.argv[3]
model = sys.argv[4] if len(sys.argv) > 4 else "gemma-4-31b-it"
split = sys.argv[5] if len(sys.argv) > 5 else "eval"
bp = open(os.path.join(os.path.dirname(__file__), os.environ.get("BLUEPRINT", "blueprint_v3.txt"))).read()
rows = [json.loads(l) for l in open(src)]
rows = [r for r in rows if split == "all" or r["split"] == split]
done = set()
if os.path.exists(out): done = {json.loads(l)["row_id"] for l in open(out)}
todo = [r for r in rows if r["row_id"] not in done]
def work(r):
    if mode == "plain":
        inp = f"Vastaa kysymykseen selkosuomeksi tämän tekstin perusteella.\n\n{r['context']}\n\nKysymys: {r['question_fi']}"
        kw = {}
    else:
        inp = f"{r['context']}\n\nKysymys: {r['question_fi']}"
        kw = {"instructions": bp}
    for t in range(5):
        try:
            res = c.responses.create(model=model, input=inp, **kw)
            txt = (res.output_text or "").strip()
            if txt: return {"row_id": r["row_id"], "answer": txt, "model": model, "mode": mode}
        except Exception as e:
            print("retry", r["row_id"], str(e)[:200], flush=True)
            if "429" in str(e) or "Rate limit" in str(e): time.sleep(60); continue
        time.sleep(3 * (t + 1))
    return None
with open(out, "a") as f, cf.ThreadPoolExecutor(8) as ex:
    for k, x in enumerate(ex.map(work, todo)):
        if x: f.write(json.dumps(x, ensure_ascii=False) + "\n"); f.flush()
        if k % 25 == 0: print("done", k, "/", len(todo), flush=True)
print("finished")
