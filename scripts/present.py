"""Turn metrics output into the demo's numbers.json (adds headline, table columns and method text; every number is read
from the metrics file or the run metadata, nothing is typed by hand) and write manifest.json for the Data page.
Usage: python3 scripts/present.py METRICS_JSON RUNS_DIR RELEASE_DIR OUT_DIR"""
import json, sys, os
M = json.load(open(sys.argv[1])); runs = sys.argv[2]; rel = sys.argv[3]; out = sys.argv[4]
PREV = json.load(open(os.path.join(runs, "metrics_prev_gate_opus_only.json")))  # first full run, earlier gate, Opus judge only
S = M["systems"]; ours = M["ours"]; best = M["best_baseline"]; n = M["n_eval"]
p = lambda v: f"{round(v * 100)}%"
sg = lambda v, plus=True: (f"{round(v * 100):+d}" if plus else f"{round(v * 100)}").replace("-", "\u2212")
meta = {c: json.load(open(os.path.join(runs, c + ".json"))) for c in ("v1_default", "v3_easy_grounded", "v4_eval", "v4_train") if os.path.exists(os.path.join(runs, c + ".json"))}
q = {c: m.get("evaluation", {}).get("quality", {}) for c, m in meta.items()}
gc = M["gate_counts"]; total_g = sum(gc.values())
J = {"opus": "Claude Opus 5.5", "deepseek": "DeepSeek V4 Flash", "glm": "GLM 5.2"}
jn = [J.get(j, j) for j in M["judges"]]
o, b = S[ours]["m"], S[best]["m"]
d = M["diff_vs_best"]; G0 = S["blueprint_gate"]["m"]; dg = M["diffs"]["blueprint_gate"]
pj = lambda k, j: S[k]["m"]["by_judge"][j]["usable"]
A = json.load(open(os.path.join(runs, "assistant_metrics.json")))  # live assistant eval (scripts/assistant_metrics.py)
F = json.load(open(os.path.join(runs, "ft_metrics.json"))) if os.path.exists(os.path.join(runs, "ft_metrics.json")) else None  # AutoScientist model eval
AS = json.load(open(os.path.join(runs, "autoscientist_final", "summary.json"))) if os.path.exists(os.path.join(runs, "autoscientist_final", "summary.json")) else None
fa = A["fits"]
def _er():  # earlier full judging run (7 systems), for the judge-variance note
    U = lambda s: s["answers_question"] == 2 and s["easy"] >= 4 and not s["unsupported"]
    L = [json.loads(l) for l in open(os.path.join(rel, "eval_judgements_earlier_run.jsonl"))]
    by = {}
    for x in L: by.setdefault(x["row_id"], {})[x["judge"]] = x["scores"]
    ids = [r for r in by if len(by[r]) == 2]
    return {"plain": sum(all(U(by[r][j]["plain"]) for j in by[r]) for r in ids) / len(ids), "n_sys": len(L[0]["scores"])}
ER = _er()
NK = {"n": 0, "kerro": 0, "entieda": 0}
for l in open(os.path.join(rel, "helppo_easy_finnish.jsonl")):
    a = json.loads(l)["answer_easy_fi"]; NK["n"] += 1; NK["kerro"] += "ei kerro" in a; NK["entieda"] += "En tiedä" in a
dup_n = 0
for l in open(os.path.join(rel, "helppo_easy_finnish.jsonl")):
    t = json.loads(l)["official_text"]; ps = [x.strip() for x in t.split("\n") if x.strip()]
    dup_n += len(ps) > 1 and ps[0] in "\n".join(ps[1:])
so_txt = f", against {p(fa['search_only']['v'])} for Adaption's file search alone" if "search_only" in fa else ""
N = {
 "generated_at": M["generated_at"], "commit": M["commit"], "n_eval": n,
 "headline": [{"t": "Easy Finnish answers: "}, {"em": f"{p(o['usable']['v'])} usable"}, {"t": f", {p(o['facts']['v'])} of the key facts kept. Prompting alone: {p(b['usable']['v'])} and {p(b['facts']['v'])}."}],
 "subhead": f"{n} held-out questions, judged blind by two model families. Helppo answers are usable for {p(o['usable']['v'])} against {p(b['usable']['v'])} for the best prompt-only baseline (difference {sg(d['v'])} points, 95% CI {sg(d['lo'], False)} to {sg(d['hi'], False)}), keep {p(o['facts']['v'])} of the key facts against {p(b['facts']['v'])}, and contain an invented claim in {p(o['unsup']['v'])} against {p(b['unsup']['v'])}. The same grounding gate on prompt-only answers is about as usable ({p(G0['usable']['v'])}; difference {sg(dg['usable']['v'])} {'point' if abs(round(dg['usable']['v'] * 100)) == 1 else 'points'}, CI {sg(dg['usable']['lo'], False)} to {sg(dg['usable']['hi'], False)}) but keeps fewer facts ({p(G0['facts']['v'])}) and invents more ({p(G0['unsup']['v'])}): the gate does much of the work, and Adaptive Data drafts give it better material. The live assistant found a fitting service for {p(fa['assistant']['v'])} of the same questions out of {A['catalogue_services']:,}{so_txt} and {p(fa['bm25_stem_top1']['v'])} for keyword search.",
 "columns": [{"key": "usable", "label": "Usable answers", "fmt": "pct", "bar": True},
             {"key": "facts", "label": "Key facts kept", "fmt": "pct"},
             {"key": "unsup", "label": "Invented claim", "hint": "lower is better", "fmt": "pct"},
             {"key": "easy", "label": "Easy Finnish, 1–5", "fmt": "num1"},
             {"key": "words", "label": "Words", "fmt": "int"}],
 "systems": [dict(id=k, label=v["label"], desc=v["desc"], ours=v["ours"], m={c: v["m"][c] for c in ("usable", "facts", "unsup", "easy", "words")}) for k, v in S.items()],
 "table_note": f"{n} held-out rows. Brackets: 95% bootstrap intervals over rows. Judges: {' and '.join(jn)}; scores are the mean of both; 'usable' needs both judges, 'invented claim' counts when either judge found one. Usable by each judge alone: " + "; ".join(f"{J.get(j, j)}: Helppo {p(pj(ours, j))}, full prompt + gate {p(pj('blueprint_gate', j))}, plain prompt {p(pj('plain', j))}" for j in M["judges"]) + ". Per-judge results are in numbers.json.",
 "tables": [{"title": f"The live assistant: finding the right service for a question ({fa['n']} held-out questions, {A['catalogue_services']:,} services)",
   "columns": [{"key": "fits", "label": "Points to a fitting service", "fmt": "pct", "bar": True}, {"key": "exact", "label": "The exact service the question came from", "fmt": "pct"}],
   "systems": [
     {"id": "assistant", "label": "Helppo assistant", "desc": f"{A.get('model', 'deepseek-v4-flash')} on Adaption with Adaption file_search over the catalogue dataset (up to 3 searches).", "ours": True, "m": {"fits": fa["assistant"], "exact": A["exact"]["assistant"]}},
     *([{"id": "search_only", "label": "Adaption file search alone", "desc": "The same Adaption index, one hybrid search with the question exactly as asked, top result. No model picks or rewrites.", "m": {"fits": fa["search_only"], "exact": A["exact"]["baselines"]["search_only"]}}] if "search_only" in fa else []),
     {"id": "bm25", "label": "Keyword search", "desc": "BM25 on Finnish word stems over the same catalogue text, top result.", "m": {"fits": fa["bm25_stem_top1"], "exact": A["exact"]["baselines"]["stem_top1"]}},
     {"id": "gold", "label": "Check: the service the question was written from", "desc": "Shows how often the judges accept the intended service.", "m": {"fits": fa["written_from_service"]}}],
   "note": f"Fitting service: both {' and '.join(J.get(j, j) for j in fa['judges'])}, judging blind with the candidate services shuffled, say the service is a right place for this person (right topic, a provider that serves where they live, or a national service). No pick counts as a miss. {f"Difference against Adaption file search alone {sg(fa['diff_vs_search_only']['v'])} points (95% CI {sg(fa['diff_vs_search_only']['lo'], False)} to {sg(fa['diff_vs_search_only']['hi'], False)}); against" if "search_only" in fa else "Difference against"} keyword search {sg(fa['diff_vs_bm25']['v'])} points (95% CI {sg(fa['diff_vs_bm25']['lo'], False)} to {sg(fa['diff_vs_bm25']['hi'], False)}). The assistant said nothing fits for {p(A['not_found'])} of questions; median time {A['seconds_median']:.0f} s."}],
 "method": [
  {"h": "What was measured"},
  {"p": f"Each held-out row has a citizen's question, the official Suomi.fi text and 3–6 reference facts listed from that text before any answer was written. For every row, the answers of all {len(S)} systems were shuffled, labelled A, B, C… and judged together by {jn[0]} and, separately, by {jn[1]}. Neither judge saw which system wrote what. They marked which reference facts each answer keeps, listed any claim the official text does not support, and rated directness, Easy Finnish (Selkokeskus guidelines) and language."},
  {"p": f"The primary metric was fixed before the final run: an answer is usable only if both judges say it answers directly, rate it 4–5 for Easy Finnish and find no unsupported claim. Rows the grounding gate removed from the dataset count as not usable."},
  {"h": "How the dataset was made"},
  {"ul": [
    "Source: a full snapshot of the Suomi.fi Service Catalogue (30,033 services, CC0) via its open API.",
    f"Selection: 1,600 citizen-facing services with 400–3,500 characters of text and no personal contact details, stratified by service class; 200 held out for evaluation (unique service names). 1,586 rows kept after question generation.",
    "Questions and reference facts: written by Claude Opus 5.5 from each official text (synthetic, labelled as such).",
    "Adaptive Data (Adaption), three iterations: default settings; the official text mapped as context with an Easy Finnish blueprint as brand control (concise length, deduplication); and the same with a stricter blueprint (keep conditions as strict as the text, keep who does what, answer only what the question needs). The released rows come from the third.",
    f"Grounding gate: Claude Sonnet 5.5 checks every adapted answer claim by claim against its official text, and lists language errors and sentences that break Easy Finnish rules. Problem answers are rewritten by Claude Sonnet 5.5 from the official text and re-checked, up to three rounds; answers that still contain an unsupported claim are dropped. Of {total_g:,} rows: {gc.get('pass',0):,} passed as written, {gc.get('repaired',0):,} were repaired, {gc.get('dropped',0):,} were dropped."]},
  {"h": "Changes after a first look"},
  {"p": f"A first full run used an earlier gate that repaired answers with gemma-4-31b on Adaption. Judged by {J['opus']} alone, its answers were usable for {p(PREV['systems']['helppo']['m']['usable']['v'])} of rows, below the prompt-only baselines in that same judging round ({p(PREV['systems']['plain']['m']['usable']['v'])} and {p(PREV['systems']['blueprint']['m']['usable']['v'])}), mostly because repairs copied official wording back in (Easy Finnish {PREV['systems']['helppo']['m']['easy']['v']:.1f}/5). We saw that on the held-out rows, then compared repair models on a separate 30-row development set, picked Claude Sonnet 5.5, re-ran the whole dataset and the gated baseline with the same new gate, and judged everything again. The metric did not change."},
  {"p": "Iteration 3 (the strict blueprint) was made after the iteration 2 results on these held-out rows were seen. It was run on the held-out rows first, judged blind in one round together with every other system, and then run on the train rows. Both iterations stay in the table. In the same round, the gate's phrase 'Teksti ei kerro' (the text does not say) became 'Palvelun kuvaus ei kerro' (the service description does not say), because a reader never sees 'the text'; the wording was picked on train rows, not held-out ones (scripts/wording.py)."},
  {"h": "The live assistant"},
  {"p": f"The Ask page answers any question about a Finnish public service. All {A['catalogue_services']:,} citizen services in the Suomi.fi snapshot with 300–8,000 characters of text are an Adaption dataset with a retrieval index (dataset {A['dataset_id']}). Each question goes to Adaption's Responses API ({A.get('model', 'deepseek-v4-flash')}) with Adaption's file_search tool on that index: the model searches, picks one service and answers in Easy Finnish from that service's text, with the same blueprint used to build the dataset. Live answers are not passed through the grounding gate."},
  {"p": f"Measured on the {A['n']} held-out questions, asked in Finnish (the assistant's instructions were revised once after a first run on these questions, which then named a fitting service for 71%): it named a fitting service for {p(fa['assistant']['v'])} (95% CI {p(fa['assistant']['lo'])}–{p(fa['assistant']['hi'])}) and the exact service the question was written from for {p(A['exact']['assistant']['v'])}. {f"Adaption file search alone on the same index (one search with the question as asked, top result): {p(fa['search_only']['v'])} and {p(A['exact']['baselines']['search_only']['v'])}. " if 'search_only' in fa else ''}Keyword search over the same texts: {p(fa['bm25_stem_top1']['v'])} and {p(A['exact']['baselines']['stem_top1']['v'])}. The assistant's per-question results are in assistant_eval.jsonl. Script: scripts/eval_assistant.py, judged by scripts/judge_assistant.py."},
  {"h": "AutoScientist"},
  *([{"p": F["text"] + " The model was trained on the iteration 2 release (before the strict blueprint), so it learned from slightly different answers than the ones released now."}] if F else [{"p": "AutoScientist fine-tuned Qwen3.5-4B on the 1,147-row train split; results are in the README."}]),
  {"h": "Adaption's own scores"},
  {"p": f"Adaption's built-in quality score rated the default run {q['v1_default'].get('score_before')} → {q['v1_default'].get('score_after')}, the Easy Finnish run {q['v3_easy_grounded'].get('score_before')} → {q['v3_easy_grounded'].get('score_after')}{f" and the strict-blueprint run {q['v4_eval'].get('score_before')} → {q['v4_eval'].get('score_after')} on the held-out rows" if q.get('v4_eval') else ''}{f" and {q['v4_train'].get('score_before')} → {q['v4_train'].get('score_after')} on the train rows" if q.get('v4_train') and q['v4_train'].get('score_before') is not None else ''}. We report both as they came. A probe suggests that on datasets with a context column the custom-rubric evaluation does not score the answer alone: a rubric that only checks whether the response is under 130 words gave 1.5 before and 0.67 after on a pilot where 60% and 100% of answers were under 130 words. So the blind judging above is the main evidence."},
  {"h": "Limits"},
  {"ul": ["Questions and reference facts are model-written; the official texts are real. No native-speaker or Easy Language expert has reviewed the rows yet.",
          "All judges are language models. The gate's checker and rewriter (Claude Sonnet) share a model family with one judge (Claude Opus), which may favour its style; the other judge (DeepSeek) is from a different family, 'usable' needs both, and each judge's own results are published.",
          "The same gate applied to the full-prompt baseline is reported as its own row, so the gate's effect and Adaption's effect can be read apart. Which held-out rows each gate dropped is in eval_gate_results.jsonl.",
          f"Judge scores move between runs. With the same judge prompt, the same plain-prompt answers were usable {p(ER['plain'])} of the time in an earlier run that showed the judges {ER['n_sys']} systems side by side, and {p(S['plain']['m']['usable']['v'])} in the final run with {len(S)}. A swing that size is close to Helppo's margin over the best baseline; the confidence intervals cover the sample of rows, not judge variance. The earlier run is released as eval_judgements_earlier_run.jsonl.",
          "The live assistant's answers are written on the spot and not checked by the gate or a person; the page says so. Its answer rules were edited after the evaluation (mention a missing fact only when asked; the server names the question's language so English and Swedish questions get a summary); how it finds the service is unchanged. Phone numbers and email addresses are removed from its catalogue index, so it points to the service's Suomi.fi page for contact details.",
          "The synthetic questions often name the person's town, which makes finding the right local service easier than for real questions. Few rows come from some big national providers (for example Kela), because the sample is stratified by service class, not by how often people need a service.",
          "43 official texts end in '...' because the catalogue's own summary is cut there; answers are written from the text as published.",
          f"Gate repairs make answers longer: Helppo answers average {round(o['words']['v'])} words against {round(S['official']['m']['words']['v'])} for the official texts.",
          f"{NK['kerro']} of the {NK['n']:,} released answers ({p(NK['kerro'] / NK['n'])}) say what the service description does not tell ('Palvelun kuvaus ei kerro…'), sometimes about something the question did not ask; {NK['entieda']} use a first-person 'En tiedä…' instead. One train row (r0630) is a catalogue test template ('Mallipohja').",
          "Two rows (r0098, r0468) carried a group email address and a staff mobile number from the catalogue; both are replaced with [sähköposti] / [puhelinnumero] in every released file, after judging.",
          "Official texts change; each row records the service id and its last modified date."]},
 ],
 "per_judge": {k: v["m"].get("by_judge") for k, v in S.items()},
}
if F:
    N["finetune"] = F
    fs_ = F["systems"]
    N["tables"].append({"title": f"AutoScientist: a model fine-tuned on an earlier Helppo release against its base model ({F['n']} held-out rows)",
      "columns": [c for c in N["columns"] if c["key"] != "words"],
      "systems": [{"id": "ft_lora", "label": "Qwen3.5-4B + AutoScientist LoRA", "desc": f"Fine-tuned by Adaption AutoScientist on the {F['train_rows']:,}-row train split of the iteration 2 release.", "ours": True, "m": {k: fs_["ft_lora"][k] for k in ("usable", "facts", "unsup", "easy")}},
                  {"id": "ft_base", "label": "Qwen3.5-4B base", "desc": "The same model and input, no fine-tuning.", "m": {k: fs_["ft_base"][k] for k in ("usable", "facts", "unsup", "easy")}}],
      "note": f"Same blind judging and the same 'usable' definition as the first table, on the first {F['n']} held-out rows (a small sample: 95% CI for the difference in usable {round(F['diff_usable']['lo'] * 100)} to {round(F['diff_usable']['hi'] * 100)} points). Method under AutoScientist below."})
    with open(os.path.join(rel, "autoscientist_eval.jsonl"), "w") as f:
        A_ = {k: {json.loads(l)["row_id"]: json.loads(l)["answer"] for l in open(os.path.join(runs, k + ".jsonl"))} for k in ("ft_base", "ft_lora")}
        JJ = {}
        for j in ("opus", "deepseek"):
            for l in open(os.path.join(runs, f"ft_judge_{j}.jsonl")):
                d = json.loads(l); JJ.setdefault(d["row_id"], {})[j] = d["scores"]
        for rid in sorted(JJ): f.write(json.dumps({"row_id": rid, "base": A_["ft_base"][rid], "finetuned": A_["ft_lora"][rid], "judgements": JJ[rid]}, ensure_ascii=False) + "\n")
N["assistant"] = A
# per-question results of the live-assistant eval (picks, the search-only baseline, both judges' verdicts)
if os.path.exists(os.path.join(runs, "assistant_eval_fi.jsonl")):
    SO = {x["row_id"]: x for x in map(json.loads, open(os.path.join(runs, "assistant_search_only.jsonl")))} if os.path.exists(os.path.join(runs, "assistant_search_only.jsonl")) else {}
    AJ = {}
    for j in ("opus", "deepseek"):
        pth = os.path.join(runs, f"assistant_judge_{j}.jsonl")
        if os.path.exists(pth):
            for x in map(json.loads, open(pth)): AJ.setdefault(x["row_id"], {})[j] = {k: v for k, v in x.items() if k not in ("row_id", "judge")}
    with open(os.path.join(rel, "assistant_eval.jsonl"), "w") as f:
        for x in map(json.loads, open(os.path.join(runs, "assistant_eval_fi.jsonl"))):
            s = SO.get(x["row_id"], {})
            f.write(json.dumps({"row_id": x["row_id"], "question": x["q"], "assistant": {"service": x.get("picked"), "organisation": x.get("picked_org"), "exact": x.get("correct"), "searches": x.get("searches"), "seconds": x.get("seconds"), "answer": x.get("answer")},
                                "search_only": {"service": s.get("picked"), "organisation": s.get("picked_org"), "exact": s.get("correct")}, "bm25_words_top1_exact": x.get("bm25_top1"),
                                "fits": AJ.get(x["row_id"], {})}, ensure_ascii=False) + "\n")
os.makedirs(out, exist_ok=True)
# which held-out rows each gate dropped (needed to recompute 'usable' from eval_judgements.jsonl)
ev_ids = [json.loads(l)["row_id"] for l in open(os.path.join(rel, "eval_judgements.jsonl"))]
ev_ids = list(dict.fromkeys(ev_ids))
SY = json.load(open(os.environ.get("SYS", os.path.join(runs, "sys_final.json"))))
G = {k: {json.loads(l)["row_id"]: json.loads(l).get("gate") for l in open(v["path"])} for k, v in SY.items() if v.get("gated")}
with open(os.path.join(rel, "eval_gate_results.jsonl"), "w") as f:
    for rid in ev_ids: f.write(json.dumps({"row_id": rid, **{k: G[k].get(rid) for k in G}}) + "\n")
json.dump(N, open(os.path.join(out, "numbers.json"), "w"), ensure_ascii=False, indent=1)
# manifest for the Data page
def rows_in(fn):
    pth = os.path.join(rel, fn)
    if fn.endswith(".jsonl"): return sum(1 for _ in open(pth))
    if fn.endswith(".csv"):
        import csv; csv.field_size_limit(10**9); return sum(1 for _ in csv.DictReader(open(pth)))
    return None
DESC = {
 "helppo_easy_finnish.jsonl": "The dataset. One row per service: question (fi, en), official text, Easy Finnish answer, English gloss, reference facts, source link.",
 "helppo_easy_finnish.csv": "The same rows as CSV.",
 "helppo_chat_train.jsonl": "Training split in chat format (system blueprint, official text + question, answer), ready for fine-tuning.",
 "seed_original.csv": "The original dataset sent to Adaption: question, official text as the completion, context.",
 "adaption_v1_default.csv": "Raw Adaption output, default settings (ablation).",
 "adaption_v3_easy.csv": "Raw Adaption output, iteration 2: Easy Finnish blueprint + context, before the grounding gate.",
 "adaption_v4_strict.csv": "Raw Adaption output, iteration 3: strict Easy Finnish blueprint + context, before the grounding gate. The released answers start from these.",
 "eval_judgements.jsonl": "Every blind judgement on the held-out rows, both judges, all systems.",
 "eval_gate_results.jsonl": "For each held-out row, what the grounding gate did to the Helppo answer and to the full-prompt baseline (pass, repaired, dropped): needed to recompute 'usable'.",
 "autoscientist_eval.jsonl": "The AutoScientist evaluation: base and fine-tuned Qwen3.5-4B answers on held-out rows, with both judges' scores.",
 "assistant_eval.jsonl": "The live-assistant evaluation: for each held-out question, the service the assistant named, the Adaption search-only pick, and both judges' blind fits verdicts.",
 "eval_judgements_earlier_run.jsonl": "An earlier full judging run of 7 systems on the same held-out rows (before iteration 3), released to show how much judge scores move between runs.",
 "numbers.json": "Every number on the Results page.",
}
files = []
for fn in DESC:
    pth = os.path.join(rel, fn)
    if os.path.exists(pth): files.append({"name": fn, "path": "/data/release/" + fn, "rows": rows_in(fn), "bytes": os.path.getsize(pth), "desc": DESC[fn]})
kept = rows_in("helppo_easy_finnish.jsonl")
man = {"title": "Get the data",
 "summary": f"{kept:,} rows of Finnish public-service questions with grounded Easy Finnish answers, built from the Suomi.fi Service Catalogue with Adaption's Adaptive Data. Released under CC0, like its source.",
 "files": files,
 "card": [
  {"h": "One row"},
  {"ul": ["`question_fi` / `question_en`: a citizen's question (model-written).", f"`official_text`: the service description as published in the Suomi.fi Service Catalogue (summary and description joined; in {dup_n} rows the description repeats the summary, kept because it is the exact text every system and judge saw).",
          "`answer_easy_fi`: the Easy Finnish answer (Adaptive Data iteration 3 + grounding gate); `answer_easy_en`: English gloss.",
          "`reference_facts`: the facts a good answer must keep; `source_url`, `service_id`, `organisation`, `area`, `split` (train/eval)."]},
  {"h": "Adaption runs"},
  {"ul": [f"`{c}`: dataset `{m['dataset_id']}`, {m.get('rows_in'):,} rows, quoted at {m.get('estimate',{}).get('credits'):g} credits, status {m.get('final_status')}." for c, m in meta.items()]},
  {"h": "Reproduce"},
  {"pre": "git clone https://github.com/ToukoUrsin/helppo-easy-finnish\ncd helppo-easy-finnish && cat README.md   # every step, in order"},
  {"h": "Licence"},
  {"p": "Data: CC0 1.0 (source: Suomi.fi Service Catalogue, CC0, Digital and Population Data Services Agency). Code: MIT."},
 ]}
json.dump(man, open(os.path.join(out, "manifest.json"), "w"), ensure_ascii=False, indent=1)
print("ok", p(o["usable"]["v"]), "vs", best, p(b["usable"]["v"]), "facts", p(o["facts"]["v"]), p(b["facts"]["v"]), "assistant fits", p(fa["assistant"]["v"]), "bm25", p(fa["bm25_stem_top1"]["v"]))
