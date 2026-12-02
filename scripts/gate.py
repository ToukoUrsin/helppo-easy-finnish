"""Grounding gate: every adapted answer is checked claim by claim against the official text by a verifier model
(GLM 5.2 via the Adaption Responses API, a model family used neither for writing nor for judging). Answers with unsupported
claims are repaired (gemma-4-31b-it, claims removed or corrected from the text) and re-checked, up to two rounds; answers
that still fail are dropped from the final dataset.
Usage: python3 scripts/gate.py ROWS_JSONL ANSWERS_JSONL OUT_JSONL [SPLIT=all]"""
import json, sys, os, re, time, concurrent.futures as cf
from adaption import Adaption
c = Adaption()
MODEL = "gemma-4-31b-it"; VERIFIER = os.environ.get("VERIFIER", "glm-5.2")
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

List every concrete claim in the answer that the official text does NOT support or that contradicts it: invented steps, forms, websites, places, prices, dates, times, contact details, conditions or promises, and wrong numbers. Be strict about meaning: a condition made stricter or looser than the text, "some" turned into "all", a discretionary benefit stated as certain, options presented as steps you must all do, or a different actor doing something all count as unsupported. Simplified wording of a stated fact is fine. A short plain-language explanation of what a common word or official term means is fine. Saying that the text does not tell something is fine. Advice to ask the organisation named above is fine. Also list words that are not real Finnish.
Return only JSON: {{"unsupported": ["claim", ...]}} (empty list if none)."""
REPAIR = """Official text:
<<<
{src}
>>>

Question: {q}

Draft answer:
<<<
{a}
>>>

These parts of the draft are not supported by the official text: {claims}
Rewrite the answer so that it contains only facts from the official text. Remove or correct the unsupported parts; do not add anything new. Keep the Easy Finnish style. Return only the new answer."""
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
    t = llm(VERIFY.format(src=r["official_text"], q=r["question_fi"], a=a), model=VERIFIER)
    m = re.search(r"\{.*\}", t, re.S)
    return [str(x) for x in json.loads(m.group(0)).get("unsupported", [])]
def work(rid):
    r, a = rows[rid], ans[rid]
    try:
        u1 = verify(r, a)
        if not u1: return {"row_id": rid, "answer": a, "gate": "pass", "claims": []}
        cur, u, rounds = a, u1, 0
        while u and rounds < 2:
            cur = llm(REPAIR.format(src=r["official_text"], q=r["question_fi"], a=cur, claims=json.dumps(u, ensure_ascii=False)), bp)
            u = verify(r, cur); rounds += 1
        return {"row_id": rid, "answer": cur, "gate": "repaired" if not u else "dropped", "rounds": rounds, "claims": u1, "claims_after": u, "draft": a}
    except Exception as e:
        print("fail", rid, str(e)[:160], flush=True); return None
with open(out, "a") as f, cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "4"))) as ex:
    for k, x in enumerate(ex.map(work, todo)):
        if x: f.write(json.dumps(x, ensure_ascii=False) + "\n"); f.flush()
        if k % 50 == 0: print("gated", k, "/", len(todo), flush=True)
print("finished")
