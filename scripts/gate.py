"""Grounding gate: every adapted answer is checked claim by claim against the official text by a verifier model
(Claude Sonnet 5.5 via the seat pool; DeepSeek V4 Flash and GLM 5.2 on Adaption were tried first and were too slow, about one row a minute). Answers with unsupported
claims are repaired (gemma-4-31b-it, claims removed or corrected from the text) and re-checked, up to two rounds; answers
that still fail are dropped from the final dataset.
Usage: python3 scripts/gate.py ROWS_JSONL ANSWERS_JSONL OUT_JSONL [SPLIT=all]"""
import json, sys, os, re, time, concurrent.futures as cf
from adaption import Adaption
c = Adaption()
MODEL = "gemma-4-31b-it"; VERIFIER = os.environ.get("VERIFIER", "claude-sonnet-5-5")
rows_p, ans_p, out = sys.argv[1:4]
split = sys.argv[4] if len(sys.argv) > 4 else "all"
rows = {json.loads(l)["row_id"]: json.loads(l) for l in open(rows_p)}
ans = {json.loads(l)["row_id"]: json.loads(l)["answer"] for l in open(ans_p)}
done = set()
if os.path.exists(out): done = {json.loads(l)["row_id"] for l in open(out)}
todo = [rid for rid in ans if rid in rows and rid not in done and (split == "all" or rows[rid]["split"] == split)]
bp = open(os.path.join(os.path.dirname(__file__), "blueprint_v3.txt")).read()
VERIFY = """Official text (the only source of truth):
<<<
{src}
>>>

Answer to check (written in Easy Finnish for the question: {q}):
<<<
{a}
>>>

List every concrete claim in the answer that the official text does NOT support or that contradicts it: invented steps, forms, websites, places, prices, dates, times, contact details, conditions or promises, and wrong numbers. Be strict about meaning: a condition made stricter or looser than the text, "some" turned into "all", a discretionary benefit stated as certain, options presented as steps you must all do, or a different actor doing something all count as unsupported. Simplified wording of a stated fact is fine. A short plain-language explanation of what a common word or official term means is fine. Saying that the text does not tell something is fine. Advice to ask the organisation named above is fine. Separately, list Finnish language errors: wrong word forms (for example an infinitive like "Ajaa" where an instruction needs the imperative "Aja"), wrong cases, words that are not real Finnish, or sentences a native speaker would not say.
Return only JSON: {{"unsupported": ["claim", ...], "language": ["error -> correction", ...]}} (empty lists if none)."""
REPAIR = """Official text:
<<<
{src}
>>>

Question: {q}

Draft answer:
<<<
{a}
>>>

Problems found in the draft: {claims}
Rewrite the answer so that it contains only facts from the official text and correct, natural Finnish. Remove or correct the unsupported parts and fix the language errors; do not add anything new. Keep the Easy Finnish style. Return only the new answer."""
def llm(prompt, instructions=None, model=None):
    for t in range(8):
        try:
            kw = {"instructions": instructions} if instructions else {}
            txt = (c.responses.create(model=model or MODEL, input=prompt, **kw).output_text or "").strip()
            txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()
            if txt: return txt
        except Exception as e:
            print("retry", str(e)[:120], flush=True)
            if "429" in str(e) or "Rate limit" in str(e): time.sleep(60); continue
        time.sleep(3 * (t + 1))
    raise RuntimeError("llm failed")
def verify(r, a):
    p = VERIFY.format(src=r["official_text"], q=r["question_fi"], a=a)
    for attempt in range(3):
        if VERIFIER.startswith("claude"):
            sys.path.insert(0, os.path.dirname(__file__)); from llm import ask
            t = ask(p, model=VERIFIER, max_tokens=3000)
        else: t = llm(p, model=VERIFIER)
        m = re.search(r"\{.*\}", t or "", re.S)
        if not m: continue
        try: d = json.loads(m.group(0))
        except Exception: continue
        return [str(x) for x in d.get("unsupported", [])], [str(x) for x in d.get("language", [])]
    raise RuntimeError("verifier gave no JSON")
def work(rid):
    r, a = rows[rid], ans[rid]
    try:
        u1, l1 = verify(r, a)
        if not u1 and not l1: return {"row_id": rid, "answer": a, "gate": "pass", "claims": [], "language": []}
        cur, u, l, rounds = a, u1, l1, 0
        while (u or l) and rounds < 2:
            probs = [f"Not supported by the official text: {x}" for x in u] + [f"Language error: {x}" for x in l]
            cur = llm(REPAIR.format(src=r["official_text"], q=r["question_fi"], a=cur, claims=json.dumps(probs, ensure_ascii=False)), bp)
            u, l = verify(r, cur); rounds += 1
        return {"row_id": rid, "answer": cur, "gate": "dropped" if u else "repaired", "rounds": rounds, "claims": u1, "language": l1, "claims_after": u, "language_after": l, "draft": a}
    except Exception as e:
        print("fail", rid, str(e)[:160], flush=True); return None
with open(out, "a") as f, cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "4"))) as ex:
    for k, x in enumerate(ex.map(work, todo)):
        if x: f.write(json.dumps(x, ensure_ascii=False) + "\n"); f.flush()
        if k % 50 == 0: print("gated", k, "/", len(todo), flush=True)
print("finished")
