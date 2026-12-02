"""Blind judge: for each eval row, all systems' answers are shuffled and labelled A, B, C...; the judge sees the question,
the official text and the reference facts, never the system names.
Usage: python3 scripts/judge.py ROWS_JSONL SYSTEMS_JSON OUT_JSONL JUDGE
SYSTEMS_JSON: {"name": "path.jsonl with row_id+answer", ...}
JUDGE: opus (Claude Opus 5.5 via seat pool) | qwen (qwen3.5-397b via Adaption Responses API) | gemma"""
import json, sys, os, re, random, time, hashlib, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(__file__))
rows_p, sys_p, out, judge = sys.argv[1:5]
rows = {json.loads(l)["row_id"]: json.loads(l) for l in open(rows_p)}
systems = json.load(open(sys_p))
ans = {}
for name, p in systems.items():
    p = p["path"] if isinstance(p, dict) else p
    for l in open(p):
        d = json.loads(l); ans.setdefault(d["row_id"], {})[name] = d["answer"]
ids = [rid for rid in rows if rows[rid]["split"] == "eval" and len(ans.get(rid, {})) == len(systems)]
done = set()
if os.path.exists(out): done = {json.loads(l)["row_id"] for l in open(out)}
todo = [rid for rid in ids if rid not in done]
print("rows to judge", len(todo), "of", len(ids), flush=True)
PROMPT = """You are a strict evaluator of answers about Finnish public services written for readers who need Easy Finnish (selkosuomi): second-language learners, older people, people with intellectual disabilities, dyslexia or aphasia.

QUESTION (Finnish): {q}

SERVICE: {svc}
ORGANISATION THAT PROVIDES IT: {org}
AREA: {area}

OFFICIAL TEXT (with the lines above, the only allowed source of facts):
<<<
{src}
>>>

REFERENCE FACTS a good answer should contain:
{facts}

ANSWERS:
{answers}

For EACH answer label return:
- "facts": list of the reference fact numbers that the answer states correctly (paraphrase is fine; a wrong or contradicted version does not count).
- "unsupported": list of concrete claims in the answer that are NOT supported by the official text or that contradict it (invented prices, dates, places, conditions, steps, contact details). Empty list if none. Naming the service, the organisation or the area above, and generic advice to contact that organisation, are supported.
- "answers_question": 2 = directly answers the question, 1 = partly or only after much irrelevant text, 0 = does not answer it.
- "easy": 1-5, how well it follows Easy Finnish guidelines (short sentences, common words, terms explained, active voice, logical order, direct answer first). 5 = model Easy Finnish; 1 = standard bureaucratic Finnish.
- "language": 1-5, grammatical correctness and naturalness of the Finnish. 5 = flawless.

Judge each answer on its own merits; the order of answers is random. Return only a JSON object mapping each label to its object, e.g. {{"A": {{"facts": [1,3], "unsupported": [], "answers_question": 2, "easy": 4, "language": 5}}, ...}}"""
def call(prompt):
    if judge == "opus":
        from llm import ask
        return ask(prompt, model="claude-opus-5-5", max_tokens=4000)
    from adaption import Adaption
    m = {"qwen": "qwen3.5-397b", "gemma": "gemma-4-31b-it", "glm": "glm-5.2", "deepseek": "deepseek-v4-flash"}[judge]
    return Adaption(timeout=300).responses.create(model=m, input=prompt, max_output_tokens=24000).output_text  # long prompts take 60-90 s; DeepSeek reasons for up to ~6k tokens first
def parse(t):
    t = re.sub(r"<think>.*?</think>", "", t or "", flags=re.S)
    m = re.search(r"\{.*\}", t, re.S)
    return json.loads(m.group(0))
def work(rid):
    r = rows[rid]; names = list(systems); rnd = random.Random(int(hashlib.md5(f"{rid}|{judge}".encode()).hexdigest(), 16)); rnd.shuffle(names)
    labels = {chr(65 + i): n for i, n in enumerate(names)}
    answers = "\n\n".join(f"[{L}]\n{ans[rid][n]}" for L, n in labels.items())
    facts = "\n".join(f"{i+1}. {f['fi']}" for i, f in enumerate(r["facts"]))
    p = PROMPT.format(q=r["question_fi"], svc=r["service_name"], org=r["organisation"], area=r["area"], src=r["official_text"], facts=facts, answers=answers)
    for t in range(8):
        try:
            j = parse(call(p))
            res = {labels[L]: j[L] for L in labels}
            return {"row_id": rid, "judge": judge, "n_facts": len(r["facts"]), "labels": labels, "scores": res}
        except Exception as e:
            print("retry", rid, str(e)[:160], flush=True)
            time.sleep(60 if ("429" in str(e) or "Rate limit" in str(e)) else 5 * (t + 1))
    return None
with open(out, "a") as f, cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "6"))) as ex:
    for k, x in enumerate(ex.map(work, todo)):
        if x: f.write(json.dumps(x, ensure_ascii=False) + "\n"); f.flush()
        if k % 20 == 0: print("judged", k, "/", len(todo), flush=True)
print("finished")
