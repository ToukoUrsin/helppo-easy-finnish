"""For each selected service: a realistic citizen question (fi+en), 3-6 reference facts from the official text (fi+en),
and a personal-data flag. Claude Opus via the seat pool. Resumable.
Usage: python3 scripts/gen_questions.py SELECTED_JSONL OUT_JSONL"""
import json, sys, os, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(__file__))
from llm import ask_json
src, out = sys.argv[1], sys.argv[2]
rows = [json.loads(l) for l in open(src)]
done = {}
if os.path.exists(out):
    for l in open(out):
        d = json.loads(l); done[d["row_id"]] = d
todo = [r for r in rows if r["row_id"] not in done]
PROMPT = """You are preparing an instruction dataset for an assistant that answers questions about Finnish public services in Easy Finnish (selkokieli). Its users find standard Finnish hard: people learning Finnish as a second language, older people, people with intellectual disabilities, dyslexia or aphasia.

For EACH service below return:
- "row_id": as given.
- "question_fi": one realistic question in everyday Finnish that such a person might ask and that the official text answers. Short, first person, plain words, their situation where natural; name the municipality if the service is local. Do not copy the official wording or the service name verbatim.
- "question_en": the same question in English.
- "facts": 3 to 6 key facts from the official text that a useful answer to THIS question must contain (who can get it, what to do, where, cost, deadline, what to bring, processing time). Each fact atomic and stated in the text. Objects: {"fi": "...", "en": "..."}.
- "personal_data": true only if the text names a private individual or gives a personal phone number or email (organisation contact info does not count).

Return only a JSON array, one object per service, same order.

SERVICES:
"""
def work(batch):
    body = "\n\n".join(f"### row_id={r['row_id']}\nPalvelu: {r['service_name']}\nJärjestäjä: {r['organisation']}\nAlue: {r['area']}\nVirallinen teksti:\n{r['official_text']}" for r in batch)
    res = ask_json(PROMPT + body, model="claude-opus-5-5", max_tokens=6000)
    return [x for x in res if isinstance(x, dict) and x.get("row_id")]
batches = [todo[i:i+6] for i in range(0, len(todo), 6)]
with open(out, "a") as f, cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "8"))) as ex:
    futs = [ex.submit(work, b) for b in batches]
    for k, fu in enumerate(cf.as_completed(futs)):
        try:
            for x in fu.result(): f.write(json.dumps(x, ensure_ascii=False) + "\n")
            f.flush()
        except Exception as e: print("batch failed", e, flush=True)
        if k % 20 == 0: print("batches", k, "/", len(batches), flush=True)
print("done")
