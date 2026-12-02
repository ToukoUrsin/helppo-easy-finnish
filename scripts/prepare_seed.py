"""Join selected services with generated questions into the seed dataset.
Usage: python3 scripts/prepare_seed.py SELECTED_JSONL QUESTIONS_JSONL OUTDIR
Writes OUTDIR/rows.jsonl (everything), OUTDIR/seed_original.csv (prompt, completion, context, row_id) for Adaption."""
import json, sys, csv, os
sel = {json.loads(l)["row_id"]: json.loads(l) for l in open(sys.argv[1])}
qs = {}
for l in open(sys.argv[2]):
    d = json.loads(l); qs[d["row_id"]] = d
out = sys.argv[3]; os.makedirs(out, exist_ok=True)
rows = []
for rid, r in sel.items():
    q = qs.get(rid)
    if not q or q.get("personal_data") or not q.get("question_fi") or len(q.get("facts") or []) < 2: continue
    r = dict(r, question_fi=q["question_fi"], question_en=q["question_en"], facts=q["facts"])
    r["context"] = f"Palvelu: {r['service_name']}\nJärjestäjä: {r['organisation']}\nAlue: {r['area']}\n\nVirallinen teksti:\n{r['official_text']}"
    rows.append(r)
with open(f"{out}/rows.jsonl", "w") as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
with open(f"{out}/seed_original.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["row_id", "prompt", "completion", "context"])
    for r in rows: w.writerow([r["row_id"], r["question_fi"], r["official_text"], r["context"]])
print("rows", len(rows), "eval", sum(r["split"] == "eval" for r in rows))
