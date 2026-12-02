"""Tiny Claude helper for build-time work (runs through the local seat pool via ANTHROPIC_BASE_URL)."""
import anthropic, json, re, time, os
_c = anthropic.Anthropic()
def ask(prompt, model="claude-opus-5-5", max_tokens=2000, system=None, tries=6):
    for i in range(tries):
        try:
            kw = dict(model=model, max_tokens=max_tokens, messages=[{"role":"user","content":prompt}])
            if system: kw["system"] = system
            r = _c.messages.create(**kw)
            return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        except Exception as e:
            time.sleep(min(60, 4 * (i + 1)))
            last = e
    raise last
def ask_json(prompt, **kw):
    t = ask(prompt, **kw)
    m = re.search(r"\{.*\}|\[.*\]", t, re.S)
    return json.loads(m.group(0))
