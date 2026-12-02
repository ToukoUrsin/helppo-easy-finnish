"""Resume the PTV snapshot from ids.jsonl in parallel workers (same API, same output format).
Usage: python3 scripts/fetch_ptv_rest.py OUTDIR START WORKERS"""
import json, sys, time, urllib.request, concurrent.futures as cf
API = "https://api.palvelutietovaranto.suomi.fi/api/v11"
out, start, W = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ids = [json.loads(l)["id"] for l in open(f"{out}/ids.jsonl")][start:]
def get(url):
    for i in range(6):
        try:
            with urllib.request.urlopen(url, timeout=90) as r: return json.load(r)
        except Exception: time.sleep(2 + 4*i)
    return []
batches = [ids[i:i+100] for i in range(0, len(ids), 100)]
with open(f"{out}/services_rest.jsonl", "w") as f, cf.ThreadPoolExecutor(W) as ex:
    for k, res in enumerate(ex.map(lambda b: get(f"{API}/Service/serviceWithGD/list?guids=" + ",".join(b)), batches)):
        for s in res: f.write(json.dumps(s, ensure_ascii=False) + "\n")
        if k % 20 == 0: print("batch", k, "of", len(batches), flush=True)
print("done", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), flush=True)
