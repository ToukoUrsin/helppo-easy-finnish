"""Compute numbers.json from blind judge outputs and the answer files.
Usage: python3 scripts/metrics.py ROWS_JSONL SYSTEMS_JSON JUDGE_OPUS JUDGE_2 GATE_JSONL OUT_JSON
Primary metric (fixed before the final run): a row's answer is USABLE when BOTH judges say it answers the question
directly (2/2), it scores >= 4/5 on Easy Finnish, and it contains no claim unsupported by the official text.
Rows the grounding gate dropped from the dataset count as not usable for the gated system."""
import json, sys, re, random, statistics as st, subprocess, time
rows_p, sys_p, j1_p, j2_p, gate_p, out = sys.argv[1:7]
rows = {json.loads(l)["row_id"]: json.loads(l) for l in open(rows_p)}
systems = json.load(open(sys_p))
J = {}
for p in (j1_p, j2_p):
    for l in open(p):
        d = json.loads(l); J.setdefault(d["judge"], {})[d["row_id"]] = d
judges = list(J)
ids = sorted(set.intersection(*[set(J[j]) for j in judges]))
gate = {json.loads(l)["row_id"]: json.loads(l) for l in open(gate_p)} if gate_p != "-" else {}
# a gated system may name its own gate file ("gate" key); otherwise its answer file is the gate output
GATES = {}
for name, meta in systems.items():
    if meta.get("gated"):
        gp = meta.get("gate", meta["path"])
        GATES[name] = {json.loads(l)["row_id"]: json.loads(l) for l in open(gp)}
ans = {}
for name, meta in systems.items():
    for l in open(meta["path"]):
        d = json.loads(l); ans.setdefault(name, {})[d["row_id"]] = d["answer"]
WORD = re.compile(r"[^\W_]+(?:[-'’][^\W_]+)*")
def mech(t):
    w = WORD.findall(t); s = [x for x in re.split(r"(?<=[.!?])\s+|\n+", t) if WORD.search(x)]
    return {"words": len(w), "wps": len(w) / max(1, len(s)), "long": sum(len(x) >= 13 for x in w) / max(1, len(w))}
def per_row(name, rid):
    sc = [J[j][rid]["scores"][name] for j in judges]
    n = J[judges[0]][rid]["n_facts"]
    facts = st.mean(len(set(s["facts"])) / n for s in sc)
    unsup = [bool(s["unsupported"]) for s in sc]
    usable_each = [s["answers_question"] == 2 and s["easy"] >= 4 and not s["unsupported"] for s in sc]
    dropped = systems[name].get("gated") and GATES[name].get(rid, {}).get("gate") == "dropped"
    m = mech(ans[name][rid])
    return {"usable": float(all(usable_each) and not dropped), "usable_any": float(any(usable_each) and not dropped),
            "facts": facts, "unsup": float(any(unsup)), "unsup_both": float(all(unsup)),
            "easy": st.mean(s["easy"] for s in sc), "lang": st.mean(s["language"] for s in sc),
            "answers": st.mean(s["answers_question"] == 2 for s in sc), **m}
def boot(vals, B=2000, seed=0):
    r = random.Random(seed); n = len(vals)
    ms = sorted(sum(vals[r.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return {"v": sum(vals) / n, "lo": ms[int(.025 * B)], "hi": ms[int(.975 * B) - 1]}
res = {}
for name in systems:
    R = [per_row(name, rid) for rid in ids]
    res[name] = {k: boot([x[k] for x in R]) for k in R[0]}
    for k in ("words", "wps", "long"): res[name][k] = {"v": st.mean(x[k] for x in R)}
    # per-judge breakdown
    dropped_ids = {rid for rid in ids if systems[name].get("gated") and GATES[name].get(rid, {}).get("gate") == "dropped"}
    res[name]["n_dropped"] = len(dropped_ids)
    res[name]["by_judge"] = {j: {"usable": st.mean(float(J[j][rid]["scores"][name]["answers_question"] == 2 and J[j][rid]["scores"][name]["easy"] >= 4 and not J[j][rid]["scores"][name]["unsupported"] and rid not in dropped_ids) for rid in ids),
                                 "facts": st.mean(len(set(J[j][rid]["scores"][name]["facts"])) / J[j][rid]["n_facts"] for rid in ids),
                                 "easy": st.mean(J[j][rid]["scores"][name]["easy"] for rid in ids),
                                 "unsup": st.mean(float(bool(J[j][rid]["scores"][name]["unsupported"])) for rid in ids)} for j in judges}
# paired difference: ours vs best baseline on the primary metric
ours = [n for n, m in systems.items() if m.get("ours")][0]
bases = [n for n, m in systems.items() if m.get("baseline")]
naive = [n for n in bases if systems[n].get("naive")] or bases
best = max(naive, key=lambda n: res[n]["usable"]["v"])  # strongest prompt-only baseline
def pdiff(b, k="usable"): return boot([per_row(ours, rid)[k] - per_row(b, rid)[k] for rid in ids], seed=1)
dd = pdiff(best)
diffs = {b: {k: pdiff(b, k) for k in ("usable", "facts", "unsup", "easy")} for b in bases}
try: commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
except Exception: commit = ""
gc = {}
for g in (GATES.get(ours) or gate).values(): gc[g["gate"]] = gc.get(g["gate"], 0) + 1
out_d = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "commit": commit, "n_eval": len(ids), "judges": judges,
         "primary": "usable", "ours": ours, "best_baseline": best, "diff_vs_best": dd, "diffs": diffs, "gate_counts": gc,
         "systems": {n: {"label": systems[n]["label"], "desc": systems[n]["desc"], "ours": bool(systems[n].get("ours")), "baseline": bool(systems[n].get("baseline")), "naive": bool(systems[n].get("naive")), "gated": bool(systems[n].get("gated")), "m": res[n]} for n in systems}}
json.dump(out_d, open(out, "w"), indent=1)
for n in systems: print(f"{n:22s} usable {res[n]['usable']['v']:.3f} [{res[n]['usable']['lo']:.3f},{res[n]['usable']['hi']:.3f}]  facts {res[n]['facts']['v']:.2f}  unsup {res[n]['unsup']['v']:.2f}  easy {res[n]['easy']['v']:.2f}  words {res[n]['words']['v']:.0f}  wps {res[n]['wps']['v']:.1f}")
print("ours", ours, "best baseline", best, "diff", dd)
