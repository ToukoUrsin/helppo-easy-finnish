"""Upload a seed CSV to Adaption and run Adaptive Data with a named configuration. Prints and saves run metadata.
Usage: python3 scripts/run_adaption.py SEED_CSV CONFIG OUT_JSON [--estimate]
CONFIG: v1_default | v2_easy"""
import json, sys, time, os
from adaption import Adaption
c = Adaption()
seed, cfg, out = sys.argv[1], sys.argv[2], sys.argv[3]
estimate = "--estimate" in sys.argv
bp = open(os.path.join(os.path.dirname(__file__), "blueprint.txt")).read()
CONFIGS = {
  "v1_default": dict(column_mapping={"prompt": "prompt", "completion": "completion"},
                     recipe_specification={"recipes": {"deduplication": True}}),
  "v3_easy_grounded": dict(column_mapping={"prompt": "prompt", "completion": "completion", "context": ["context"]},
                  recipe_specification={"recipes": {"deduplication": True}},
                  brand_controls={"length": "concise", "blueprint": open(os.path.join(os.path.dirname(__file__), "blueprint_v3.txt")).read()}),
  "v4_easy_strict": dict(column_mapping={"prompt": "prompt", "completion": "completion", "context": ["context"]},
                  recipe_specification={"recipes": {"deduplication": True}},
                  brand_controls={"length": "concise", "blueprint": open(os.path.join(os.path.dirname(__file__), "blueprint_v4.txt")).read()}),
  "v2_easy": dict(column_mapping={"prompt": "prompt", "completion": "completion", "context": ["context"]},
                  recipe_specification={"recipes": {"deduplication": True}},
                  brand_controls={"length": "concise", "blueprint": bp}),
}
kw = CONFIGS[cfg]
meta = {"config": cfg, "settings": {k: v for k, v in kw.items()}, "seed": os.path.basename(seed)}
d = c.datasets.upload_file(seed)
meta["dataset_id"] = d.dataset_id
st = c.datasets.wait_for_completion(d.dataset_id, timeout=900)
meta["ingest_status"] = st.status; meta["rows_in"] = getattr(st, "row_count", None)
est = c.datasets.adapt(d.dataset_id, estimate=True, **kw)
meta["estimate"] = {"credits": est.estimated_credits_consumed, "minutes": est.estimated_minutes}
print(json.dumps(meta, default=str), flush=True)
if not estimate:
    r = c.datasets.adapt(d.dataset_id, **kw)
    meta["run_id"] = r.run_id; meta["launched_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
json.dump(meta, open(out, "w"), indent=1, default=str)
print("saved", out, flush=True)
