"""Generate answers to held-out questions with Qwen3.5-4B, base or with the AutoScientist LoRA (CPU).
Usage: python3 gen.py base|lora OUT_JSONL [SHARD=0] [SHARDS=1] [LIMIT] [DTYPE=bf16|fp32]"""
import json, sys, time, os, torch
from transformers import AutoTokenizer, AutoModelForImageTextToText
which, out = sys.argv[1], sys.argv[2]
shard = int(sys.argv[3]) if len(sys.argv) > 3 else 0; shards = int(sys.argv[4]) if len(sys.argv) > 4 else 1
limit = int(sys.argv[5]) if len(sys.argv) > 5 else 10**9
dt = torch.float32 if (len(sys.argv) > 6 and sys.argv[6] == "fp32") else torch.bfloat16
torch.set_num_threads(len(os.sched_getaffinity(0)))
t0 = time.time()
tok = AutoTokenizer.from_pretrained("lora")
m = AutoModelForImageTextToText.from_pretrained("Qwen/Qwen3.5-4B", dtype=dt)
if which == "lora":
    from peft import PeftModel
    m = PeftModel.from_pretrained(m, "lora"); m = m.merge_and_unload()
m.eval(); print("loaded", round(time.time() - t0), "s, threads", torch.get_num_threads(), dt, flush=True)
rows = [json.loads(l) for l in open("rows_eval.jsonl")][shard::shards][:limit]
done = set()
if os.path.exists(out): done = {json.loads(l)["row_id"] for l in open(out)}
with open(out, "a") as f:
    for r in rows:
        if r["row_id"] in done: continue
        msgs = [{"role": "user", "content": r["context"] + "\n\nKysymys: " + r["question_fi"]}]
        try: p = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        except Exception: p = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        ids = tok(p, return_tensors="pt")
        t = time.time()
        with torch.no_grad(): o = m.generate(**ids, max_new_tokens=320, do_sample=False)
        a = tok.decode(o[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        if "</think>" in a: a = a.split("</think>", 1)[1].strip()
        n = int(o.shape[1] - ids["input_ids"].shape[1])
        f.write(json.dumps({"row_id": r["row_id"], "answer": a, "seconds": round(time.time() - t, 1), "new_tokens": n, "prompt_tokens": int(ids["input_ids"].shape[1])}, ensure_ascii=False) + "\n"); f.flush()
        print(r["row_id"], round(time.time() - t, 1), "s", n, "tok", flush=True)
