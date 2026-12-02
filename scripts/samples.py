"""Write data/SAMPLES.md: ten held-out rows shown in every version (original, Adaption default, Adaption + strict blueprint, final).
Usage: python3 scripts/samples.py ROWS_JSONL V1_JSONL V4_JSONL FINAL_GATE_JSONL EN_JSONL OUT_MD [N=10]"""
import json, sys
L = lambda p: {json.loads(l)["row_id"]: json.loads(l) for l in open(p)}
rows, v1, v3, fin, en = (L(p) for p in sys.argv[1:6])
n = int(sys.argv[7]) if len(sys.argv) > 7 else 10
ids = [r for r in sorted(rows) if rows[r]["split"] == "eval" and r in fin and fin[r]["gate"] != "dropped" and r in v1 and r in v3][:n]
URL = "https://www.suomi.fi/palvelut/palvelu/"
q = lambda t: "\n".join("> " + x for x in t.strip().split("\n"))
out = ["# Ten sample rows", "", f"The first {n} held-out rows (by row id) that are in the final dataset, in every version. Finnish first, English gloss of the final answer last. Full data: `helppo_easy_finnish.jsonl`.", ""]
for r in ids:
    x = rows[r]
    out += [f"## {r} · {x['service_name']}", "", f"{x['organisation']} · {x['area']} · [source]({URL}{x['service_id']})", "",
            f"**Question:** {x['question_fi']}  ", f"*{x['question_en']}*", "",
            f"**Original (the official text, {len(x['official_text'].split())} words), first 400 characters:**", "", q(x['official_text'][:400] + ("…" if len(x['official_text']) > 400 else "")), "",
            f"**Adaption, default settings ({len(v1[r]['answer'].split())} words):**", "", q(v1[r]['answer']), "",
            f"**Adaption, official text as context + strict Easy Finnish blueprint, the draft the gate starts from ({len(v3[r]['answer'].split())} words):**", "", q(v3[r]['answer']), "",
            f"**Final Helppo answer, after the grounding gate ({fin[r]['gate']}, {len(fin[r]['answer'].split())} words):**", "", q(fin[r]['answer']), "",
            "**English gloss of the final answer:**", "", q(en.get(r, {}).get("en", "") or "(missing)"), "", "---", ""]
open(sys.argv[6], "w").write("\n".join(out))
print("wrote", len(ids))
