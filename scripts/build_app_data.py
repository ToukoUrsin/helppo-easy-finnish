"""Build the demo's data files and the public release from the pipeline outputs.
Usage: python3 scripts/build_app_data.py CONFIG_JSON
CONFIG keys: rows, final (gate output jsonl), en (translations jsonl), judge (opus judge jsonl on eval rows),
numbers (metrics output), web (web dir), release (release dir), runs (list of Adaption run meta json paths), extra_files"""
import json, sys, os, csv, shutil, re
C = json.load(open(sys.argv[1]))
rows = {json.loads(l)["row_id"]: json.loads(l) for l in open(C["rows"])}
final = {json.loads(l)["row_id"]: json.loads(l) for l in open(C["final"])}
en = {}
if os.path.exists(C.get("en", "")):
    for l in open(C["en"]): d = json.loads(l); en[d["row_id"]] = d["en"]
judge = {}
if os.path.exists(C.get("judge", "")):
    for l in open(C["judge"]): d = json.loads(l); judge[d["row_id"]] = d
URL = "https://www.suomi.fi/palvelut/palvelu/"
kept = [rid for rid in sorted(rows) if rid in final and final[rid]["gate"] != "dropped"]
pub = os.path.join(C["web"], "public", "data"); os.makedirs(pub, exist_ok=True)
rel = C["release"]; os.makedirs(rel, exist_ok=True)

# release dataset
REL_COLS = ["row_id", "split", "service_id", "service_name", "organisation", "area", "service_class_en", "source_url",
            "question_fi", "question_en", "official_text", "answer_easy_fi", "answer_easy_en", "reference_facts", "gate"]
recs = []
for rid in kept:
    r, f = rows[rid], final[rid]
    recs.append({"row_id": rid, "split": r["split"], "service_id": r["service_id"], "service_name": r["service_name"], "organisation": r["organisation"],
                 "area": r["area"], "service_class_en": r.get("service_class_en"), "source_url": URL + r["service_id"], "source_modified": r.get("modified"),
                 "question_fi": r["question_fi"], "question_en": r["question_en"], "question_synthetic": True,
                 "official_text": r["official_text"], "answer_easy_fi": f["answer"], "answer_easy_en": en.get(rid),
                 "reference_facts": r["facts"], "gate": f["gate"]})
with open(os.path.join(rel, "helppo_easy_finnish.jsonl"), "w") as fo:
    for x in recs: fo.write(json.dumps(x, ensure_ascii=False) + "\n")
with open(os.path.join(rel, "helppo_easy_finnish.csv"), "w", newline="") as fo:
    w = csv.writer(fo); w.writerow(REL_COLS)
    for x in recs: w.writerow([json.dumps(x[k], ensure_ascii=False) if k == "reference_facts" else x[k] for k in REL_COLS])
# chat format for fine-tuning
bp = open(os.path.join(os.path.dirname(__file__), "blueprint_v3.txt")).read()
with open(os.path.join(rel, "helppo_chat_train.jsonl"), "w") as fo:
    for x in recs:
        if x["split"] != "train": continue
        ctx = f"Palvelu: {x['service_name']}\nJärjestäjä: {x['organisation']}\nAlue: {x['area']}\n\nVirallinen teksti:\n{x['official_text']}"
        fo.write(json.dumps({"messages": [{"role": "system", "content": bp}, {"role": "user", "content": ctx + "\n\nKysymys: " + x["question_fi"]}, {"role": "assistant", "content": x["answer_easy_fi"]}]}, ensure_ascii=False) + "\n")
for src, name in C.get("extra_files", []):
    if os.path.exists(src): shutil.copy(src, os.path.join(rel, name))

# demo: examples = held-out eval rows that are in the final dataset and were judged
ex = []
for rid in kept:
    r = rows[rid]
    if r["split"] != "eval": continue
    j = judge.get(rid); facts = []
    if j and C.get("ours") in j["scores"]:
        got = set(j["scores"][C["ours"]]["facts"])
        facts = [{"en": fx["en"], "kept": (i + 1) in got} for i, fx in enumerate(r["facts"])]
    ex.append({"id": rid, "service": r["service_name"], "org": r["organisation"], "area": r["area"], "url": URL + r["service_id"],
               "q_fi": r["question_fi"], "q_en": r["question_en"], "official": r["official_text"], "easy": final[rid]["answer"],
               "easy_en": en.get(rid, ""), "facts": facts})
first = C.get("first")
ex.sort(key=lambda x: (x["id"] != first, x["id"]))
json.dump(ex, open(os.path.join(pub, "examples.json"), "w"), ensure_ascii=False, separators=(",", ":"))
json.dump(ex[0], open(os.path.join(pub, "first.json"), "w"), ensure_ascii=False, separators=(",", ":"))
json.dump([{"id": rid, "s": rows[rid]["service_name"], "o": rows[rid]["organisation"], "a": rows[rid]["area"], "q": rows[rid]["question_fi"]} for rid in kept],
          open(os.path.join(pub, "services.json"), "w"), ensure_ascii=False, separators=(",", ":"))
# server-side lookup for /api/ask, with two in-context examples from the same service class (train split)
byc = {}
for rid in kept:
    if rows[rid]["split"] == "train": byc.setdefault(rows[rid].get("service_class") or "", []).append(rid)
ask = {}
for rid in kept:
    r = rows[rid]; pool = [x for x in byc.get(r.get("service_class") or "", []) if x != rid]
    exs = sorted(pool, key=lambda x: abs(len(rows[x]["official_text"]) - len(r["official_text"])))[:2]
    ask[rid] = {"context": r["context"], "question_fi": r["question_fi"], "answer": final[rid]["answer"], "ex": exs}
os.makedirs(os.path.join(C["web"], "data"), exist_ok=True)
json.dump(ask, open(os.path.join(C["web"], "data", "ask.json"), "w"), ensure_ascii=False, separators=(",", ":"))
# release files are also served by the demo
dst = os.path.join(pub, "release"); os.makedirs(dst, exist_ok=True)
for fn in os.listdir(rel): shutil.copy(os.path.join(rel, fn), os.path.join(dst, fn))
print("kept", len(kept), "of", len(rows), "examples", len(ex))
