"""Extract answers from an Adaption download CSV into JSONL (row_id, answer). Usage: python3 scripts/csv_answers.py IN_CSV OUT_JSONL [column=enhanced_completion]"""
import csv, json, sys
csv.field_size_limit(10**9)
col = sys.argv[3] if len(sys.argv) > 3 else "enhanced_completion"
n = 0
with open(sys.argv[2], "w") as f:
    for r in csv.DictReader(open(sys.argv[1])):
        a = (r.get(col) or "").strip()
        if r.get("row_id") and a: f.write(json.dumps({"row_id": r["row_id"], "answer": a}, ensure_ascii=False) + "\n"); n += 1
print("answers", n)
