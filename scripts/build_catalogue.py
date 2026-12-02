"""Build the searchable catalogue for the live assistant: every citizen-facing service in the Suomi.fi snapshot
with a usable Finnish description and no personal contact details (same filters as select_rows.py, no sampling).
Usage: python3 scripts/build_catalogue.py RAW_SERVICES_JSONL[,MORE] OUT_CSV OUT_JSON"""
import json, sys, re, csv, hashlib
src, out_csv, out_json = sys.argv[1], sys.argv[2], sys.argv[3]
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(\+358|\b0\d{1,3})[\s-]?\d{2,4}[\s-]?\d{2,4}")
URL = re.compile(r"https?://\S+|www\.\S+")
def pick(descs, typ, lang="fi"):
    for d in descs or []:
        if d.get("type") == typ and d.get("language") == lang and d.get("value"):
            return d["value"].strip()
    return ""
def name(xs, lang="fi"):
    for x in xs or []:
        if x.get("language") == lang: return x.get("value")
    return None
rows, seen_ids, seen_txt = [], set(), set()
for line in (l for p in src.split(",") for l in open(p)):
    s = json.loads(line)
    if s["id"] in seen_ids: continue
    seen_ids.add(s["id"])
    D = s.get("serviceDescriptions"); nm = name(s.get("serviceNames"))
    if not nm: continue
    summ = pick(D, "Summary") or pick(D, "GD_Summary")
    desc = pick(D, "Description") or pick(D, "GD_BackgroundDescription")
    instr = pick(D, "UserInstruction") or pick(D, "GD_UserInstruction")
    req = " ".join(r["value"] for r in (s.get("requirements") or []) if r.get("language") == "fi" and r.get("value"))
    parts = []
    # a summary cut off with "..." that the description repeats in full adds nothing
    # (and a summary the description starts with is a duplicate)
    if summ and not desc.startswith(summ.strip()) and not (summ.rstrip().endswith("...") and desc.startswith(summ.rstrip()[:-3].rstrip()[:60])): parts.append(summ)
    if desc and desc != summ: parts.append(desc)
    if instr: parts.append("Toimi näin: " + instr)
    if req: parts.append("Edellytykset: " + req)
    for lab, typ in (("Maksut", "ChargeTypeAdditionalInfo"), ("Määräaika", "DeadLine"), ("Käsittelyaika", "ProcessingTime"), ("Voimassaoloaika", "ValidityTime")):
        v = pick(D, typ) or pick(D, "GD_" + typ)
        if v: parts.append(lab + ": " + v)
    # contact details are removed rather than the service skipped: the live assistant must find big national services too
    text = PHONE.sub("[puhelinnumero]", EMAIL.sub("[sähköposti]", URL.sub("", "\n\n".join(parts)))).replace("[at]", "@").strip()
    if not (300 <= len(text) <= 8000): continue
    tg = [t.get("code") or "" for t in s.get("targetGroups") or []]
    if not any(c.startswith("KR1") for c in tg): continue
    h = hashlib.sha1(re.sub(r"\W+", "", text.lower()).encode()).hexdigest()
    if h in seen_txt: continue
    seen_txt.add(h)
    orgs = [o["organization"]["name"] for o in (s.get("organizations") or []) if o.get("roleType") == "Responsible" and o.get("organization")]
    muni = [name(m.get("name")) for a in s.get("areas") or [] for m in a.get("municipalities") or []]
    muni = [m for m in muni if m]
    area = "koko Suomi" if (s.get("areaType") or "").startswith("Nationwide") else ", ".join(muni[:3]) + (" ym." if len(muni) > 3 else "")
    rows.append(dict(service_id=s["id"], service=nm, service_en=name(s.get("serviceNames"), "en") or "", organisation=orgs[0] if orgs else "", area=area, text=text))
with open(out_csv, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["service_id", "service", "service_en", "organisation", "area", "text"]); w.writeheader(); w.writerows(rows)
json.dump({r["service_id"]: {k: r[k] for k in ("service", "organisation", "area")} for r in rows}, open(out_json, "w"), ensure_ascii=False)
print("catalogue", len(rows), "services; nationwide", sum(r["area"] == "koko Suomi" for r in rows))
