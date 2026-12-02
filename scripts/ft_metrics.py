"""Score the AutoScientist model against its base model on held-out rows, from scripts/judge.py output (same blind
judging and the same 'usable' definition as the main evaluation; nothing is dropped).
Usage: python3 scripts/ft_metrics.py ROWS_JSONL SYSTEMS_JSON AUTOSCIENTIST_JSON OUT_JSON JUDGE_JSONL [JUDGE_JSONL ...]
SYSTEMS_JSON: {"ft_base": path, "ft_lora": path} (gen output: row_id, answer, new_tokens)"""
import json, sys, re, random, statistics as st
rows_p, sys_p, as_p, out = sys.argv[1:5]; jps = sys.argv[5:]
rows = {r["row_id"]: r for r in map(json.loads, open(rows_p))}
SY = json.load(open(sys_p)); AS = json.load(open(as_p))
gen = {k: {d["row_id"]: d for d in map(json.loads, open(p["path"] if isinstance(p, dict) else p))} for k, p in SY.items()}
J = {}
for p in jps:
    for x in map(json.loads, open(p)): J.setdefault(x["judge"], {})[x["row_id"]] = x
ids = sorted(set.intersection(*[set(v) for v in J.values()]))
random.seed(7)
def ci(vals, B=2000):
    n = len(vals); bs = sorted(st.mean(random.choices(vals, k=n)) for _ in range(B))
    return {"v": st.mean(vals), "lo": bs[int(.025 * B)], "hi": bs[int(.975 * B) - 1]}
def per(k, rid):
    sc = {j: J[j][rid]["scores"][k] for j in J}; nf = J[next(iter(J))][rid]["n_facts"]
    return {"usable": float(all(s["answers_question"] == 2 and s["easy"] >= 4 and not s["unsupported"] for s in sc.values())),
            "facts": st.mean(len(set(s["facts"])) / nf for s in sc.values()),
            "unsup": float(any(s["unsupported"] for s in sc.values())),
            "easy": st.mean(s["easy"] for s in sc.values()), "language": st.mean(s["language"] for s in sc.values()),
            "words": len(re.findall(r"\w+", gen[k][rid]["answer"])), "capped": float(gen[k][rid].get("new_tokens", 0) >= 320)}
S = {k: {m: ci([per(k, r)[m] for r in ids]) for m in ("usable", "facts", "unsup", "easy", "language", "words", "capped")} for k in SY}
F = AS["final"]; hp = F["best_hyperparams"]
res = {"n": len(ids), "judges": sorted(J), "model": F["model"], "run_id": F["id"], "train_rows": AS["train_rows"],
       "iterations": F["iterations_completed"], "platform_best_win_rate": F["best_win_rate"], "platform_target_win_rate": F["target_win_rate"],
       "hyperparams": {k: hp[k] for k in ("training_type", "n_epochs", "learning_rate", "lora_r")}, "systems": S,
       "diff_usable": ci([per("ft_lora", r)["usable"] - per("ft_base", r)["usable"] for r in ids])}
p = lambda v: f"{round(v * 100)}%"
b, l = S["ft_base"], S["ft_lora"]
res["text"] = (f"AutoScientist fine-tuned {F['model']} on the {AS['train_rows']:,}-row train split ({int(F['iterations_completed'])} iterations; best: LoRA r{int(hp['lora_r'])}, "
  f"{int(hp['n_epochs'])} epochs, learning rate {hp['learning_rate']:g}). Its own evaluation reported a best win rate of {F['best_win_rate']:.2f} against a target of {F['target_win_rate']:.1f}. "
  f"We downloaded the adapter and ran base and fine-tuned model ourselves (CPU, greedy, at most 320 new tokens, the same official text + question as input and no instructions) "
  f"on the first {len(ids)} held-out rows, judged blind like the main evaluation. Usable: fine-tuned {p(l['usable']['v'])} against base {p(b['usable']['v'])} (difference {round(res['diff_usable']['v'] * 100)} points, 95% CI {round(res['diff_usable']['lo'] * 100)} to {round(res['diff_usable']['hi'] * 100)}); "
  f"key facts kept {p(l['facts']['v'])} against {p(b['facts']['v'])}; answers with an invented claim {p(l['unsup']['v'])} against {p(b['unsup']['v'])}; Easy Finnish {l['easy']['v']:.1f} against {b['easy']['v']:.1f}/5; words {l['words']['v']:.0f} against {b['words']['v']:.0f}"
  f" ({p(b['capped']['v'])} of base answers hit the length cap). {len(ids)} rows is a small sample: CPU generation took about 1–6 minutes per answer.")
json.dump(res, open(out, "w"), indent=1, ensure_ascii=False)
print(res["text"])
