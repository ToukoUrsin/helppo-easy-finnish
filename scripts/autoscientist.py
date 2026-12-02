"""Fine-tune a small model on the Helppo training split with Adaption AutoScientist and record its win rate.
Usage: python3 scripts/autoscientist.py ROWS_JSONL GATE_JSONL OUTDIR [MODEL=google/gemma-3-4b-it] [MAX_ITER=3]"""
import json, sys, os, csv, time
from adaption import Adaption
c = Adaption()
rows = {json.loads(l)["row_id"]: json.loads(l) for l in open(sys.argv[1])}
gate = {json.loads(l)["row_id"]: json.loads(l) for l in open(sys.argv[2])}
out = sys.argv[3]; os.makedirs(out, exist_ok=True)
model = sys.argv[4] if len(sys.argv) > 4 else "google/gemma-3-4b-it"
iters = int(sys.argv[5]) if len(sys.argv) > 5 else 3
train = [rid for rid in sorted(rows) if rows[rid]["split"] == "train" and rid in gate and gate[rid]["gate"] != "dropped"]
p = os.path.join(out, "autoscientist_train.csv")
with open(p, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["prompt", "completion"])
    for rid in train: w.writerow([rows[rid]["context"] + "\n\nKysymys: " + rows[rid]["question_fi"], gate[rid]["answer"]])
meta = {"model": model, "max_iterations": iters, "train_rows": len(train)}
d = c.datasets.upload_file(p, processing_mode="raw", column_mapping={"prompt": "prompt", "completion": "completion"})
meta["dataset_id"] = d.dataset_id
while True:
    st = c.datasets.get_status(d.dataset_id)
    if st.status == "failed": raise SystemExit("ingest failed " + str(st))
    if st.row_count is not None: break
    time.sleep(5)
meta["rows_ingested"] = st.row_count
try:
    rec = c.autoscientist.recommend_hyperparams(dataset_id=d.dataset_id, model=model)
    meta["recommended"] = rec.model_dump() if hasattr(rec, "model_dump") else str(rec)
except Exception as e: meta["recommend_error"] = str(e)[:300]
run = c.autoscientist.create(dataset_id=d.dataset_id, model=model, training_method="instruction", max_iterations=iters)
meta["run_id"] = run.id; meta["launched_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
json.dump(meta, open(os.path.join(out, "autoscientist.json"), "w"), indent=1, default=str)
print("launched", run.id, flush=True)
while True:
    r = c.autoscientist.get(run.id)
    if r.status in ("succeeded", "failed", "cancelled"): break
    print("status", r.status, getattr(r, "best_win_rate", None), flush=True); time.sleep(120)
meta["final"] = r.model_dump() if hasattr(r, "model_dump") else str(r)
meta["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
json.dump(meta, open(os.path.join(out, "autoscientist.json"), "w"), indent=1, default=str)
print("done", r.status, getattr(r, "best_win_rate", None), flush=True)
