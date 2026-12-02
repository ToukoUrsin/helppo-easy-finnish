"""Lookup table for the live assistant: maps a service found by Adaption's file_search (name | organisation | area)
back to its Suomi.fi id, and marks services that are also rows of the Helppo dataset.
Usage: python3 scripts/build_live_index.py CATALOGUE_META_JSON HELPPO_JSONL OUT_JSON"""
import json, sys, re
meta = json.load(open(sys.argv[1]))
norm = lambda s: re.sub(r"\s+", " ", (s or "").strip().lower())
idx = {}
for sid, m in meta.items():
    idx.setdefault(norm(m["service"]) + "|" + norm(m["organisation"]), []).append([sid, m["area"]])
helppo = {}
for l in open(sys.argv[2]):
    r = json.loads(l); helppo[r["service_id"]] = r["row_id"]
json.dump({"n": len(meta), "idx": idx, "helppo": helppo}, open(sys.argv[3], "w"), ensure_ascii=False, separators=(",", ":"))
print("services", len(meta), "keys", len(idx), "helppo", len(helppo))
