"""Grounding gate: every adapted answer is checked claim by claim against the official text by a verifier model
(Claude Sonnet 5.5 via the seat pool; DeepSeek V4 Flash and GLM 5.2 on Adaption were tried first and were too slow, about one row a minute).
The verifier also lists Finnish language errors and sentences that break Easy Finnish rules. Answers with any problem are
repaired (REPAIRER env, default gemma-4-31b-it on Adaption) and re-checked, up to ROUNDS rounds (default 2); answers that
still contain an unsupported claim are dropped from the final dataset.
Usage: python3 scripts/gate.py ROWS_JSONL ANSWERS_JSONL OUT_JSONL [SPLIT=all]"""
import json, sys, os, re, time, concurrent.futures as cf
from adaption import Adaption
c = Adaption(timeout=300)
MODEL = os.environ.get("REPAIRER", "gemma-4-31b-it"); VERIFIER = os.environ.get("VERIFIER", "claude-sonnet-5-5")
ROUNDS = int(os.environ.get("ROUNDS", "2"))
rows_p, ans_p, out = sys.argv[1:4]
split = sys.argv[4] if len(sys.argv) > 4 else "all"
rows = {json.loads(l)["row_id"]: json.loads(l) for l in open(rows_p)}
ans = {json.loads(l)["row_id"]: json.loads(l)["answer"] for l in open(ans_p)}
done = set()
if os.path.exists(out): done = {json.loads(l)["row_id"] for l in open(out)}
todo = [rid for rid in ans if rid in rows and rid not in done and (split == "all" or rows[rid]["split"] == split)]
if os.environ.get("REVERSE"): todo.reverse()  # a second process can work from the other end
SKIP = os.environ.get("SKIP_FILE")  # ...and skip rows the first process has already written
def skipped(rid):
    if not SKIP or not os.path.exists(SKIP): return False
    return any(json.loads(l)["row_id"] == rid for l in open(SKIP))
bp = open(os.path.join(os.path.dirname(__file__), "blueprint_v3.txt")).read()
VERIFY = """Service: {svc}
Organisation that provides it: {org}
Area: {area}

Official text (with the lines above, the only source of truth):
<<<
{src}
>>>

Answer to check (written in Easy Finnish for the question: {q}):
<<<
{a}
>>>

List every concrete claim in the answer that the official text does NOT support or that contradicts it: invented steps, forms, websites, places, prices, dates, times, contact details, conditions or promises, and wrong numbers. Be strict about meaning: a condition made stricter or looser than the text, "some" turned into "all", a discretionary benefit stated as certain, options presented as steps you must all do, or a different actor doing something all count as unsupported. Simplified wording of a stated fact is fine. A short plain-language explanation of what a common word or official term means is fine. Saying that the text does not tell something is fine. Naming the service, organisation or area above, and advice to ask that organisation, are fine. Separately, list Finnish language errors: wrong word forms (for example an infinitive like "Ajaa" where an instruction needs the imperative "Aja"), wrong cases, words that are not real Finnish, or sentences a native speaker would not say. Separately, list sentences that break Easy Finnish (selkosuomi) rules: a sentence with more than one main idea or over about 12 words, an official or rare term left unexplained, passive voice or nominal style where an active verb would do, or wording copied from the official text that a reader with weak Finnish would not understand.
Return only JSON: {{"unsupported": ["claim", ...], "language": ["error -> correction", ...], "hard": ["sentence -> simpler version", ...]}} (empty lists if none)."""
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
Rewrite the answer so that it contains only facts from the official text and correct, natural Finnish. Remove or correct the unsupported parts, fix the language errors and simplify the hard sentences; do not add anything new. Write Easy Finnish: the direct answer first, one idea per sentence, short sentences, everyday words, explain any official term in simple words, active voice. Never copy long sentences from the official text; say the same fact in simpler words. Return only the new answer."""
# REPAIR_MODE=minimal: edit only the flagged sentences and keep the rest of the Adaption draft word for word
REPAIR_MIN = """Official text:
<<<
{src}
>>>

Question: {q}

Draft answer:
<<<
{a}
>>>

Problems found in the draft: {claims}
Edit the draft as little as possible. Change only the sentences these problems name; copy every other sentence exactly as it is, in the same order. For a claim the text does not support, correct it to what the text says or delete it. For a language error, fix the words. For a sentence that breaks Easy Finnish rules, use the simpler version or split it into short sentences. Do not add new facts or new sentences beyond what a fix needs. Return only the edited answer."""
MODE = os.environ.get("REPAIR_MODE", "rewrite")
def llm(prompt, instructions=None, model=None):
    if (model or MODEL).startswith("claude"):
        sys.path.insert(0, os.path.dirname(__file__)); from llm import ask
        return re.sub(r"<think>.*?</think>", "", ask(prompt if not instructions else instructions + "\n\n" + prompt, model=model or MODEL, max_tokens=2000) or "", flags=re.S).strip()
    for t in range(8):
        try:
            kw = {"instructions": instructions} if instructions else {}
            if not (model or MODEL).startswith("gemma"): kw["max_output_tokens"] = 24000  # reasoning models need room
            txt = (c.responses.create(model=model or MODEL, input=prompt, **kw).output_text or "").strip()
            txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()
            if txt: return txt
        except Exception as e:
            print("retry", str(e)[:120], flush=True)
            if "429" in str(e) or "Rate limit" in str(e): time.sleep(60); continue
        time.sleep(3 * (t + 1))
    raise RuntimeError("llm failed")
def verify(r, a):
    p = VERIFY.format(svc=r["service_name"], org=r["organisation"], area=r["area"], src=r["official_text"], q=r["question_fi"], a=a)
    for attempt in range(3):
        if VERIFIER.startswith("claude"):
            sys.path.insert(0, os.path.dirname(__file__)); from llm import ask
            t = ask(p, model=VERIFIER, max_tokens=3000)
        else: t = llm(p, model=VERIFIER)
        m = re.search(r"\{.*\}", t or "", re.S)
        if not m: continue
        try: d = json.loads(m.group(0))
        except Exception: continue
        return [str(x) for x in d.get("unsupported", [])], [str(x) for x in d.get("language", [])], [str(x) for x in d.get("hard", [])]
    raise RuntimeError("verifier gave no JSON")
def work(rid):
    if skipped(rid): return None
    r, a = rows[rid], ans[rid]
    try:
        u1, l1, h1 = verify(r, a)
        if not u1 and not l1 and not h1: return {"row_id": rid, "answer": a, "gate": "pass", "claims": [], "language": [], "hard": []}
        cur, u, l, h, rounds = a, u1, l1, h1, 0
        while (u or l or h) and rounds < ROUNDS:
            probs = [f"Not supported by the official text: {x}" for x in u] + [f"Language error: {x}" for x in l] + [f"Not Easy Finnish: {x}" for x in h]
            cur = llm((REPAIR_MIN if MODE == "minimal" else REPAIR).format(src=r["context"], q=r["question_fi"], a=cur, claims=json.dumps(probs, ensure_ascii=False)), bp)
            u, l, h = verify(r, cur); rounds += 1
        if not cur.strip(): u = u or ["repair returned an empty answer"]
        return {"row_id": rid, "answer": cur, "gate": "dropped" if u else "repaired", "rounds": rounds, "claims": u1, "language": l1, "hard": h1, "claims_after": u, "language_after": l, "hard_after": h, "draft": a}
    except Exception as e:
        print("fail", rid, str(e)[:160], flush=True); return None
with open(out, "a") as f, cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "4"))) as ex:
    for k, x in enumerate(ex.map(work, todo)):
        if x: f.write(json.dumps(x, ensure_ascii=False) + "\n"); f.flush()
        if k % 50 == 0: print("gated", k, "/", len(todo), flush=True)
print("finished")
