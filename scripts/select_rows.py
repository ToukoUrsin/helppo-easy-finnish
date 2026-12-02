"""Pick a diverse, privacy-safe sample of services and build the official Finnish text for each.
Usage: python3 scripts/select_rows.py RAW_SERVICES_JSONL OUT_JSONL [N_TOTAL]"""
import json, sys, re, hashlib, random, collections
random.seed(7)
src, out = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 1600
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(\+358|\b0\d{1,3})[\s-]?\d{2,4}[\s-]?\d{2,4}")
URL = re.compile(r"https?://\S+|www\.\S+")
def pick(descs, typ, lang="fi"):
    for d in descs or []:
        if d.get("type") == typ and d.get("language") == lang and d.get("value"):
            return d["value"].strip()
    return ""
def fi_name(xs):
    for x in xs or []:
        if x.get("language") == "fi": return x.get("value")
    return None
rows = []; seen_ids = set()
for line in (l for p in src.split(",") for l in open(p)):
    s = json.loads(line)
    if s["id"] in seen_ids: continue
    seen_ids.add(s["id"])
    D = s.get("serviceDescriptions")
    name = fi_name(s.get("serviceNames"))
    if not name: continue
    parts = []
    summ = pick(D, "Summary") or pick(D, "GD_Summary")
    desc = pick(D, "Description") or pick(D, "GD_BackgroundDescription")
    instr = pick(D, "UserInstruction") or pick(D, "GD_UserInstruction")
    req = " ".join(r["value"] for r in (s.get("requirements") or []) if r.get("language") == "fi" and r.get("value"))
    charge = pick(D, "ChargeTypeAdditionalInfo") or pick(D, "GD_ChargeTypeAdditionalInfo")
    dl = pick(D, "DeadLine") or pick(D, "GD_DeadLine")
    pt = pick(D, "ProcessingTime") or pick(D, "GD_ProcessingTime")
    vt = pick(D, "ValidityTime") or pick(D, "GD_ValidityTime")
    if summ: parts.append(summ)
    if desc and desc != summ: parts.append(desc)
    if instr: parts.append("Toimi näin: " + instr)
    if req: parts.append("Edellytykset: " + req)
    if charge: parts.append("Maksut: " + charge)
    if dl: parts.append("Määräaika: " + dl)
    if pt: parts.append("Käsittelyaika: " + pt)
    if vt: parts.append("Voimassaoloaika: " + vt)
    text = "\n\n".join(parts)
    text = URL.sub("", text).strip()
    if not (400 <= len(text) <= 3500): continue
    if EMAIL.search(text) or PHONE.search(text) or "[at]" in text or "(at)" in text: continue
    tg = [t.get("code") or "" for t in s.get("targetGroups") or []]
    if not any(c.startswith("KR1") for c in tg): continue  # citizens only, not business-only services
    orgs = [o["organization"]["name"] for o in (s.get("organizations") or []) if o.get("roleType") == "Responsible" and o.get("organization")]
    muni = []
    for a in s.get("areas") or []:
        for m in a.get("municipalities") or []:
            n = fi_name(m.get("name"))
            if n: muni.append(n)
    area = "koko Suomi" if (s.get("areaType") or "").startswith("Nationwide") else ", ".join(muni[:3])
    cls = [c.get("code") for c in s.get("serviceClasses") or [] if c.get("code")]
    cls_en = next((x["value"] for c in s.get("serviceClasses") or [] for x in c.get("name") or [] if x.get("language") == "en"), "")
    rows.append(dict(service_id=s["id"], service_name=name, organisation=orgs[0] if orgs else "", area=area,
                     service_class=cls[0] if cls else "", service_class_en=cls_en, charge_type=s.get("serviceChargeType"),
                     nationwide=area == "koko Suomi", official_text=text, modified=s.get("modified")))
print("eligible", len(rows))
# dedupe identical texts and cap repeats of the same service name
seen = set(); byname = collections.Counter(); uniq = []
random.shuffle(rows)
rows.sort(key=lambda r: not r["nationwide"])  # nationwide first, stable
for r in rows:
    h = hashlib.sha1(re.sub(r"\W+", "", r["official_text"].lower()).encode()).hexdigest()
    key = re.sub(r"\W+", " ", r["service_name"].lower()).strip()
    if h in seen or byname[key] >= 2: continue
    seen.add(h); byname[key] += 1; uniq.append(r)
print("unique", len(uniq))
# stratify by top-level service class
groups = collections.defaultdict(list)
for r in uniq: groups[(r["service_class"] or "P0").split(".")[0]].append(r)
take = []
nat = [r for r in uniq if r["nationwide"]]
take += nat[:300]
ids = {r["service_id"] for r in take}
pools = {k: [r for r in v if r["service_id"] not in ids] for k, v in groups.items()}
while len(take) < N and any(pools.values()):
    for k in sorted(pools):
        if pools[k] and len(take) < N: take.append(pools[k].pop())
random.shuffle(take)
# held-out eval split: 200 rows whose service name does not appear in the rest
names = collections.Counter(re.sub(r"\W+", " ", r["service_name"].lower()).strip() for r in take)
ev = [r for r in take if names[re.sub(r"\W+", " ", r["service_name"].lower()).strip()] == 1][:200]
evids = {r["service_id"] for r in ev}
for i, r in enumerate(take):
    r["row_id"] = f"r{i:04d}"; r["split"] = "eval" if r["service_id"] in evids else "train"
with open(out, "w") as f:
    for r in take: f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("written", len(take), collections.Counter(r["split"] for r in take), "nationwide", sum(r["nationwide"] for r in take))
print(collections.Counter((r["service_class"] or "P0").split(".")[0] for r in take).most_common())
