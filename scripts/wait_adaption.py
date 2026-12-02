"""Wait for an Adaptive Data run, then save its evaluation and the adapted CSV.
Usage: python3 scripts/wait_adaption.py META_JSON OUT_CSV"""
import json, sys, time
from adaption import Adaption
c = Adaption()
meta = json.load(open(sys.argv[1])); did = meta["dataset_id"]
t0 = time.time()
while True:
    st = c.datasets.get_status(did)
    if st.status in ("succeeded", "failed"): break
    print("status", st.status, getattr(st, "progress", None), flush=True); time.sleep(60)
meta["final_status"] = st.status; meta["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
for i in range(90):
    ev = c.datasets.get_evaluation(did)
    if ev.status in ("succeeded", "failed", "skipped"): break
    time.sleep(20)
meta["evaluation"] = ev.model_dump(exclude_none=True) if hasattr(ev, "model_dump") else str(ev)
r = c.datasets.download(did)
open(sys.argv[2], "wb").write(r.read())
json.dump(meta, open(sys.argv[1], "w"), indent=1, default=str)
print("done", st.status, (meta["evaluation"].get("quality") if isinstance(meta["evaluation"], dict) else None), flush=True)
