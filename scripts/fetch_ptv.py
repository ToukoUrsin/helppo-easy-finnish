"""Snapshot the Suomi.fi Service Catalogue (Palvelutietovaranto, PTV) open API (CC0).
Usage: python3 scripts/fetch_ptv.py OUTDIR
Writes OUTDIR/ids.jsonl and OUTDIR/services.jsonl (one service per line, with its general description merged)."""
import json, sys, time, urllib.request, os
API = "https://api.palvelutietovaranto.suomi.fi/api/v11"
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
def get(url):
    for i in range(5):
        try:
            with urllib.request.urlopen(url, timeout=60) as r: return json.load(r)
        except Exception as e:
            time.sleep(2 + 3*i)
    raise RuntimeError(url)
ids = []
first = get(f"{API}/Service?page=1")
pages = first["pageCount"]
for p in range(1, pages+1):
    d = first if p == 1 else get(f"{API}/Service?page={p}")
    ids += d["itemList"]
    time.sleep(0.2)
with open(f"{out}/ids.jsonl", "w") as f:
    for it in ids: f.write(json.dumps(it, ensure_ascii=False) + "\n")
print("ids", len(ids), flush=True)
n = 0
with open(f"{out}/services.jsonl", "w") as f:
    for i in range(0, len(ids), 100):
        guids = ",".join(x["id"] for x in ids[i:i+100])
        for s in get(f"{API}/Service/serviceWithGD/list?guids={guids}"):
            f.write(json.dumps(s, ensure_ascii=False) + "\n"); n += 1
        time.sleep(0.3)
        if i % 2000 == 0: print("fetched", n, flush=True)
print("services", n, "at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), flush=True)
