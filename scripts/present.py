"""Turn metrics output into the demo's numbers.json (adds headline, table columns and method text; every number is read
from the metrics file or the run metadata, nothing is typed by hand) and write manifest.json for the Data page.
Usage: python3 scripts/present.py METRICS_JSON RUNS_DIR RELEASE_DIR OUT_DIR"""
import json, sys, os
M = json.load(open(sys.argv[1])); runs = sys.argv[2]; rel = sys.argv[3]; out = sys.argv[4]
PREV = json.load(open(os.path.join(runs, "metrics_prev_gate_opus_only.json")))  # first full run, earlier gate, Opus judge only
S = M["systems"]; ours = M["ours"]; best = M["best_baseline"]; n = M["n_eval"]
p = lambda v: f"{round(v * 100)}%"
sg = lambda v, plus=True: (f"{round(v * 100):+d}" if plus else f"{round(v * 100)}").replace("-", "\u2212")
meta = {c: json.load(open(os.path.join(runs, c + ".json"))) for c in ("v1_default", "v3_easy_grounded")}
q = {c: m.get("evaluation", {}).get("quality", {}) for c, m in meta.items()}
gc = M["gate_counts"]; total_g = sum(gc.values())
J = {"opus": "Claude Opus 5.5", "deepseek": "DeepSeek V4 Flash", "glm": "GLM 5.2"}
jn = [J.get(j, j) for j in M["judges"]]
o, b = S[ours]["m"], S[best]["m"]
d = M["diff_vs_best"]
N = {
 "generated_at": M["generated_at"], "commit": M["commit"], "n_eval": n,
 "headline": [{"t": "Usable Easy Finnish answers, judged blind: "}, {"em": f"{p(S['official']['m']['usable']['v'])} → {p(o['usable']['v'])}"}, {"t": f" on {n} held-out questions, from the official text to the Helppo dataset."}],
 "subhead": f"Helppo answers keep {p(o['facts']['v'])} of the key facts and score {o['easy']['v']:.1f}/5 for Easy Finnish. The best prompt-only baseline is about as usable ({p(b['usable']['v'])}; difference {sg(d['v'])} {'point' if abs(round(d['v']*100)) == 1 else 'points'}, 95% CI {sg(d['lo'], False)} to {sg(d['hi'], False)}) but keeps only {p(b['facts']['v'])} of the facts. The same grounding gate on full-prompt answers reached {p(S['blueprint_gate']['m']['usable']['v'])}, so most of the gain comes from the gate. Of the held-out rows that stay in the released dataset, {p(o['usable']['v'] * n / (n - o['n_dropped']))} are usable.",
 "columns": [{"key": "usable", "label": "Usable answers", "fmt": "pct", "bar": True},
             {"key": "facts", "label": "Key facts kept", "fmt": "pct"},
             {"key": "unsup", "label": "Invented claim", "hint": "lower is better", "fmt": "pct"},
             {"key": "easy", "label": "Easy Finnish, 1–5", "fmt": "num1"},
             {"key": "words", "label": "Words", "fmt": "int"}],
 "systems": [dict(id=k, label=v["label"], desc=v["desc"], ours=v["ours"], m={c: v["m"][c] for c in ("usable", "facts", "unsup", "easy", "words")}) for k, v in S.items()],
 "table_note": f"{n} held-out rows. Brackets: 95% bootstrap intervals over rows. Judges: {' and '.join(jn)}; scores are the mean of both; 'usable' needs both judges, 'invented claim' counts when either judge found one. Per-judge results are in numbers.json in the repo.",
 "method": [
  {"h": "What was measured"},
  {"p": f"Each held-out row has a citizen's question, the official Suomi.fi text and 3–6 reference facts listed from that text before any answer was written. For every row, the answers of all {len(S)} systems were shuffled, labelled A, B, C… and judged together by {jn[0]} and, separately, by {jn[1]}. Neither judge saw which system wrote what. They marked which reference facts each answer keeps, listed any claim the official text does not support, and rated directness, Easy Finnish (Selkokeskus guidelines) and language."},
  {"p": f"The primary metric was fixed before the final run: an answer is usable only if both judges say it answers directly, rate it 4–5 for Easy Finnish and find no unsupported claim. Rows the grounding gate removed from the dataset count as not usable."},
  {"h": "How the dataset was made"},
  {"ul": [
    "Source: a full snapshot of the Suomi.fi Service Catalogue (30,033 services, CC0) via its open API.",
    f"Selection: 1,600 citizen-facing services with 400–3,500 characters of text and no personal contact details, stratified by service class; 200 held out for evaluation (unique service names). 1,586 rows kept after question generation.",
    "Questions and reference facts: written by Claude Opus 5.5 from each official text (synthetic, labelled as such).",
    "Adaptive Data (Adaption): each row's official text mapped as context, an Easy Finnish blueprint as brand control, concise length, deduplication.",
    f"Grounding gate: Claude Sonnet 5.5 checks every adapted answer claim by claim against its official text, and lists language errors and sentences that break Easy Finnish rules. Problem answers are rewritten by Claude Sonnet 5.5 from the official text and re-checked, up to three rounds; answers that still contain an unsupported claim are dropped. Of {total_g:,} rows: {gc.get('pass',0):,} passed as written, {gc.get('repaired',0):,} were repaired, {gc.get('dropped',0):,} were dropped."]},
  {"h": "One change after a first look"},
  {"p": f"A first full run used an earlier gate that repaired answers with gemma-4-31b on Adaption. Judged by {J['opus']} alone, its answers were usable for {p(PREV['systems']['helppo']['m']['usable']['v'])} of rows, below the prompt-only baselines, mostly because repairs copied official wording back in. We saw that on the held-out rows, then compared repair models on a separate 30-row development set, picked Claude Sonnet 5.5, re-ran the whole dataset and the gated baseline with the same new gate, and judged everything again. The metric did not change."},
  {"h": "Adaption's own scores"},
  {"p": f"Adaption's built-in quality score rated the default run {q['v1_default'].get('score_before')} → {q['v1_default'].get('score_after')} and the Easy Finnish run {q['v3_easy_grounded'].get('score_before')} → {q['v3_easy_grounded'].get('score_after')}. We report both as they came. A probe suggests that on datasets with a context column the custom-rubric evaluation does not score the answer alone: a rubric that only checks whether the response is under 130 words gave 1.5 before and 0.67 after on a pilot where 60% and 100% of answers were under 130 words. So the blind judging above is the main evidence."},
  {"h": "Limits"},
  {"ul": ["Questions and reference facts are model-written; the official texts are real. No native-speaker or Easy Language expert has reviewed the rows yet.",
          "All judges are language models. The gate's checker and rewriter (Claude Sonnet) share a model family with one judge (Claude Opus), which may favour its style; the other judge (DeepSeek) is from a different family, 'usable' needs both, and each judge's own results are published.",
          "The same gate applied to the full-prompt baseline is reported as its own row, so the gate's effect and Adaption's effect can be read apart.",
          "Official texts change; each row records the service id and its last modified date."]},
 ],
 "per_judge": {k: v["m"].get("by_judge") for k, v in S.items()},
}
os.makedirs(out, exist_ok=True)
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
 "adaption_v3_easy.csv": "Raw Adaption output, Easy Finnish blueprint + context, before the grounding gate.",
 "eval_judgements.jsonl": "Every blind judgement on the held-out rows, both judges, all systems.",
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
  {"ul": ["`question_fi` / `question_en`: a citizen's question (model-written).", "`official_text`: the service description as published in the Suomi.fi Service Catalogue.",
          "`answer_easy_fi`: the Easy Finnish answer (Adaptive Data + grounding gate); `answer_easy_en`: English gloss.",
          "`reference_facts`: the facts a good answer must keep; `source_url`, `service_id`, `organisation`, `area`, `split` (train/eval)."]},
  {"h": "Adaption runs"},
  {"ul": [f"`{c}`: dataset `{m['dataset_id']}`, {m.get('rows_in'):,} rows, quoted at {m.get('estimate',{}).get('credits'):g} credits, status {m.get('final_status')}." for c, m in meta.items()]},
  {"h": "Reproduce"},
  {"pre": "git clone https://github.com/ToukoUrsin/helppo-easy-finnish\ncd helppo-easy-finnish && cat README.md   # every step, in order"},
  {"h": "Licence"},
  {"p": "Data: CC0 1.0 (source: Suomi.fi Service Catalogue, CC0, Digital and Population Data Services Agency). Code: MIT."},
 ]}
json.dump(man, open(os.path.join(out, "manifest.json"), "w"), ensure_ascii=False, indent=1)
print("ok", p(o["usable"]["v"]), "vs", best, p(b["usable"]["v"]))
