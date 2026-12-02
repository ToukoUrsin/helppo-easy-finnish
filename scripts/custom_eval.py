"""Run Adaption custom-rubric evals (Easy Finnish readability, faithfulness) on an adapted dataset; saves results into META_JSON.
Usage: python3 scripts/custom_eval.py META_JSON"""
import json, sys, os, time, urllib.request, urllib.error
meta_p = sys.argv[1]; meta = json.load(open(meta_p)); did = meta["dataset_id"]
BASE = "https://api.prod.adaptionlabs.ai/api/v1"
H = {"Authorization": "Bearer " + os.environ["ADAPTION_API_KEY"], "Content-Type": "application/json"}
def req(method, path, body=None):
    r = urllib.request.Request(BASE + path, method=method, headers=H, data=json.dumps(body).encode() if body else None)
    try: return json.load(urllib.request.urlopen(r, timeout=60))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code} {e.read()[:500]!r}")
RUBRICS = {
 "easy_finnish": "The reader of the response needs Easy Finnish (selkosuomi): a second-language learner, an older person, or a person with an intellectual disability, dyslexia or aphasia. Score the response from 0 to 10 on how easy it is for this reader to understand and act on: direct answer first, short sentences (about 8 words), common words, official terms explained, active voice, clear numbered steps. 10 = model Easy Finnish; 0 = dense official Finnish.",
 "answers_question": "The prompt is a citizen's question about a Finnish public service. Score the response from 0 to 10 on how directly and usefully it answers that exact question: the answer comes first, it says what the person should do next, and it does not bury the answer in unrelated text. 10 = direct, complete, actionable answer; 0 = does not answer the question.",
}
# The API allows one running custom eval per dataset: run the rubrics one after another (reuse an existing run of the same name).
res = {}
for name, jp in RUBRICS.items():
    prev = [i for i in req("GET", f"/datasets/{did}/custom-evals")["items"] if i.get("name") == name and i["status"] != "failed"]
    x = prev[0]["custom_eval_id"] if prev else req("POST", f"/datasets/{did}/custom-evals", {"judge_prompt": jp, "name": name})["custom_eval_id"]
    for _ in range(240):
        it = {i["custom_eval_id"]: i for i in req("GET", f"/datasets/{did}/custom-evals")["items"]}[x]
        if it["status"] in ("succeeded", "failed"): res[name] = it; break
        time.sleep(20)
meta["custom_evals"] = res
json.dump(meta, open(meta_p, "w"), indent=1, default=str)
print(json.dumps({n: {k: v.get(k) for k in ("status", "score_before", "score_after", "improvement_percent", "scored_rows", "error_message")} for n, v in res.items()}))
