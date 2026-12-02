"""Replace meta-talk about "the text" in released answers with words a reader understands: "palvelun kuvaus"
(the service description, which is the official text the answer was written from).
The gate's answers often said "Teksti ei kerro hintaa" (the text does not say the price); a reader never sees "the text".
A first version said "Suomi.fi-sivu" (the Suomi.fi page) instead; on 24 train rows the DeepSeek judge then flagged that
sentence as an unsupported claim in 20 rows (4 with "Teksti", 4 with "Palvelun kuvaus"), so this wording is used.
Only these words change; nothing else in an answer is touched.
Usage: python3 scripts/wording.py IN_JSONL OUT_JSONL FIELD fi|en"""
import json, re, sys
src, out, field, lang = sys.argv[1:5]
FI = [(r"\b[Tt]ässä tekstissä\b", "palvelun kuvauksessa"), (r"\b[Tt]ämä teksti\b(?!\w)", "palvelun kuvaus"),
      (r"\b[Aa]ntamassani tekstissä\b", "palvelun kuvauksessa"), (r"\b[Aa]ntamastani tekstistä\b", "palvelun kuvauksesta"),
      (r"\b[Tt]ekstissä\b", "palvelun kuvauksessa"), (r"\b[Tt]ekstistä\b", "palvelun kuvauksesta"), (r"\b[Tt]ekstin\b", "palvelun kuvauksen"),
      (r"\b[Tt]eksti\b(?!\w)", "palvelun kuvaus")]
EN = [(r"\b[Ii]n (the|this) text\b", "in the service description"), (r"\b[Tt](he|his) text\b", "the service description")]
R = FI if lang == "fi" else EN
def sub(s):  # keep the capital letter of the words it replaces
    return lambda m: (s[0].upper() + s[1:]) if m.group(0)[0].isupper() else s
n_rows = n_sub = 0
with open(out, "w") as fo:
    for l in open(src):
        d = json.loads(l); a = d.get(field) or ""; k = 0
        for p, s in R:
            a, c = re.subn(p, sub(s), a); k += c
        if k: n_rows += 1; n_sub += k; d[field] = a
        fo.write(json.dumps(d, ensure_ascii=False) + "\n")
print(json.dumps({"rows_changed": n_rows, "replacements": n_sub}))
