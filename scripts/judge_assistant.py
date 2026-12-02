"""Blind relevance judge for the live assistant eval. For each held-out question the judge sees up to three services,
shuffled and labelled A, B, C...: the one the assistant picked, the top BM25 (Finnish stems) result, the service the
question was written from, and the picks of any EXTRA systems. It never sees which is which. For each it says whether the service is a right place for
this person to get this help (right topic, and a provider that serves them: their municipality or wellbeing area,
or a national or online service). The written-from service works as a check on the judge.
Usage: python3 scripts/judge_assistant.py ROWS_JSONL CATALOGUE_CSV EVAL_JSONL OUT_JSONL opus|deepseek"""
import json, sys, os, re, random, hashlib, time, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(__file__))
from catsearch import BM25
rows_p, cat_p, ev_p, out, judge = sys.argv[1:6]
rows = {r["row_id"]: r for r in map(json.loads, open(rows_p)) if r["split"] == "eval"}
E = [e for e in map(json.loads, open(ev_p)) if "correct" in e and e["row_id"] in rows]
S = BM25(cat_p)
norm = lambda s: re.sub(r"\s+", " ", (s or "").strip().lower())
by_name = {}
for d in S.cat: by_name.setdefault((norm(d["service"]), norm(d["organisation"])), d)
by_id = {d["service_id"]: d for d in S.cat}
# EXTRA="name=eval.jsonl,...": more systems' picks (row_id, picked, picked_org) judged in the same prompt
EXTRA = {}
for kv in filter(None, os.environ.get("EXTRA", "").split(",")):
    name, p = kv.split("=", 1); EXTRA[name] = {x["row_id"]: x for x in map(json.loads, open(p))}
done = set()
if os.path.exists(out): done = {json.loads(l)["row_id"] for l in open(out)}
PROMPT = """A person in Finland asked this question:

QUESTION: {q}

Below are public services from the Suomi.fi Service Catalogue, in random order. For EACH service decide: is it a right place for this person to get what they ask for? Say yes only if (1) the service is about what they ask, not just a related topic, and (2) it can serve this person: if they name where they live, a provider for that municipality or wellbeing area, or a national or online service open to them; a service only for another municipality's residents is no.

{svcs}

Return only a JSON object mapping each label to {{"fits": true or false, "why": "max 15 words"}}."""
def card(d): return f"SERVICE: {d['service']}\nPROVIDER: {d['organisation']}\nAREA: {d['area']}\nTEXT: {d['text'][:2500]}"
def call(p):
    if judge == "opus":
        from llm import ask
        return ask(p, model="claude-opus-5-5", max_tokens=1500)
    from adaption import Adaption
    return Adaption(timeout=300).responses.create(model="deepseek-v4-flash", input=p, max_output_tokens=12000).output_text
def work(e):
    r = rows[e["row_id"]]
    cand = {}
    gold = by_id.get(r["service_id"]) or by_name.get((norm(r["service_name"]), norm(r["organisation"])))
    pick = by_name.get((norm(e.get("picked")), norm(e.get("picked_org"))))
    top = (S.search(e["q"], 1) or [None])[0]
    ext = [(n, by_name.get((norm(m.get(e["row_id"], {}).get("picked")), norm(m.get(e["row_id"], {}).get("picked_org"))))) for n, m in EXTRA.items()]
    for k, d in [("assistant", pick), ("bm25", top), ("gold", gold)] + ext:
        if d: cand.setdefault(d["service_id"], {"d": d, "who": []})["who"].append(k)
    ids = list(cand); random.Random(int(hashlib.md5(f"{e['row_id']}|{judge}".encode()).hexdigest(), 16)).shuffle(ids)
    labels = {chr(65 + i): sid for i, sid in enumerate(ids)}
    p = PROMPT.format(q=e["q"], svcs="\n\n".join(f"[{L}]\n{card(cand[sid]['d'])}" for L, sid in labels.items()))
    for att in range(4):
        try:
            t = re.sub(r"<think>.*?</think>", "", call(p) or "", flags=re.S)
            j = json.loads(re.search(r"\{.*\}", t, re.S).group(0)); break
        except Exception as ex:
            j = None; time.sleep(61 if "429" in str(ex) else 5)
    if j is None: return None
    res = {"row_id": e["row_id"], "judge": judge, "assistant": None, "bm25": None, "gold": None, **{n: None for n in EXTRA}, "why": {}}
    for L, sid in labels.items():
        v = j.get(L, {})
        for who in cand[sid]["who"]: res[who] = bool(v.get("fits")); res["why"][who] = v.get("why", "")
    for k in ["assistant", "bm25", *EXTRA]: res[k] = bool(res[k])  # no pick / no result = does not fit
    return res
todo = [e for e in E if e["row_id"] not in done]
print("to judge", len(todo), flush=True)
with open(out, "a") as f, cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "6"))) as ex:
    for res in ex.map(work, todo):
        if res: f.write(json.dumps(res, ensure_ascii=False) + "\n"); f.flush()
R = [json.loads(l) for l in open(out)]
print(judge, len(R), {k: round(sum(bool(x[k]) for x in R) / len(R), 3) for k in ("assistant", "bm25", "gold", *EXTRA)})
