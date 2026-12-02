# Six draft quality gates (constitution v6.26), rules only: no model calls, zero cost, drafts only.
import json, os, re, glob, datetime, collections

radar = json.load(open("public/radar.json", encoding="utf-8"))
REPOS, LICENSES, NUMS = {}, set(), set()
for team, lst in radar.get("teams", {}).items():
    for e in lst:
        REPOS[e["repo"].lower()] = e
        LICENSES.add(str(e.get("license", "")).upper())
        for k in ("stars",):
            NUMS.add(str(e.get(k)))
_st = [e["stars"] for lst in radar.get("teams", {}).values() for e in lst if isinstance(e.get("stars"), int)]
DERIVED = " ".join(str(x) for x in (len(_st), sum(_st), max(_st), min(_st), round(sum(_st) / len(_st), 1), round(sum(_st) / len(_st)), len(radar.get("teams", {}))))
RADAR_TEXT = (json.dumps(radar, ensure_ascii=False) + " " + DERIVED).lower()   # derived: count, sum, max, min, mean
AR_DIG = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
PUBLIC = {"E5", "E8", "E15", "E16", "E17", "E22", "E23", "E38"}       # public-facing roles: Egyptian dialect expected
EGY = ["مش", "دي", "ده", "دا", "بتاع", "عشان", "كده", "إزاي", "ازاي", "فيه", "بيبدأ", "بتعمل", "اللي", "لسه", "خلي", "وفر"]
BAD_WORDS = ["فبركة"]
CLAIM_WORDS = ["ممتاز", "مشهور", "يتصدر", "الأفضل", "الأشهر", "الأقوى", "الأسرع", "رائد", "الأنسب", "أفضل"]
HUMAN_WORDS = ["تسويق", "أمن", "ترخيص", "لون", "ألوان", "خط ", "ذوق", "معرفة عامة", "قرار", "____", "[   ]"]

def words(t): return re.findall(r"[\w\u0600-\u06FF'-]+", t)

def strip_noise(t, task=""):
    # ignore list numbering (1. 2.), identifiers with digits (f52_channels, el10) and numbers quoted in the task itself
    tt = t.translate(AR_DIG)
    tt = re.sub(r"(?m)^\s*\d+\s*[.)\-]\s+", "", tt)
    tt = re.sub(r"[A-Za-z_]+\d+[A-Za-z_\d]*|\d+[A-Za-z_]+[\w]*", " ", tt)
    for n in set(re.findall(r"\d[\d,.]*\d|\d", (task or "").translate(AR_DIG))):
        tt = re.sub(r"(?<![\d.,])" + re.escape(n) + r"(?![\d])", " ", tt)
    return tt

def gate_source(t, task=""):
    issues = []
    tt = strip_noise(t, task)
    for m in set(re.findall(r"[\w.-]+/[\w.-]+", tt)):
        if m.startswith(".") or ("." in m and not re.search(r"[A-Za-z]", m.split("/")[0])): continue
        if m.lower() not in REPOS and re.search(r"[A-Za-z]", m) and len(m) > 5:
            issues.append("repo not in radar: " + m)
    for n in set(re.findall(r"\d[\d,.]*\d|\d", tt)):
        v = n.replace(",", "")
        if len(v) >= 3 or "." in v:
            if v not in RADAR_TEXT.replace(",", "") and v not in {"2026"}:
                issues.append("number not in radar: " + v)
    for lic in set(re.findall(r"(?:AGPL|GPL|LGPL|MPL|Apache)[-\w.]*|\bMIT\b|BSD[-\w]*", tt)):
        if not any(l == lic.upper() or l.startswith(lic.upper().rstrip(".")) for l in LICENSES):
            issues.append("license not in radar: " + lic)
    return issues

def gate_task(t, task):
    issues = []
    tt = strip_noise(t, "")
    if re.search(r"(بلا|بدون|دون ذكر) (أي )?(أرقام|ارقام)", task or "") and re.search(r"\d", tt):
        issues.append("numbers present but task forbids numbers")
    m = re.search(r"(\d+) كلمة كحد أقصى", task or "")
    if m and len(words(t)) > int(m.group(1)) + 5:
        issues.append("too long: %d words > %s" % (len(words(t)), m.group(1)))
    m = re.search(r"(?:اقترح|اكتب|اذكر|ضع|حدّد|حدد) (\d+) ", task or "")
    if m:
        n = int(m.group(1)); items = [l for l in t.split("\n") if re.match(r"\s*(\d+[.)]|[-•*])", l)]
        if items and len(items) != n:
            issues.append("asked %d items, found %d" % (n, len(items)))
    if not t.strip(): issues.append("empty")
    return issues

def gate_spell(t):
    issues = []
    if re.search(r"[\u0600-\u06FF][A-Za-z]{1,2}(?![A-Za-z])|(?<![A-Za-z])[A-Za-z]{1,2}[\u0600-\u06FF]", t): issues.append("stray latin letters glued to arabic")
    if re.search(r"[\u0621-\u064A]\u0640[\u0621-\u064A]", t): issues.append("tatweel inside arabic word")
    if re.search(r"  +", t): issues.append("double spaces")
    for w in BAD_WORDS:
        if w in t: issues.append("wrong word: " + w)
    for w in re.findall(r"[\u0600-\u06FF]+", re.sub(r"[\u064B-\u0652]", "", t)):
        if len(w) > 14: issues.append("possibly glued word: " + w)
    return issues

def gate_dialect(t, code):
    n = sum(1 for w in EGY if re.search(r"(?<![\u0600-\u06FF])" + w + r"(?![\u0600-\u06FF])", t))
    if code in PUBLIC and n < 1: return ["public text without Egyptian markers"]
    if code not in PUBLIC and n > 4: return ["internal analysis too colloquial (%d markers)" % n]
    return []

def sents(t): return [re.sub(r"\W+", " ", s).strip() for s in re.split(r"[.\n!؟?]", t) if len(s.split()) >= 5]

def human(t, other_fail):
    hits = [w for w in HUMAN_WORDS if w in t] + ["claim word: " + w for w in CLAIM_WORDS if w in t]
    return hits

REP_CAP = 4
def ents(t):
    tt = t.translate(AR_DIG)
    out = {m.lower() for m in re.findall(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", tt) if len(m) > 5}
    out |= {m for m in re.findall(r"\b\d{4,}\b", tt)}
    return out

def run(items):
    # items: list of dict(id, code, task, text). Repetition = same repo name or big number in more than REP_CAP drafts.
    owners = collections.defaultdict(set)
    for it in items:
        for e in ents(it["text"]): owners[e].add(it["id"])
    res = []
    for it in items:
        t = it["text"]
        g = {"source": gate_source(t, it.get("task", "")), "task": gate_task(t, it.get("task", "")), "spelling": gate_spell(t), "dialect": gate_dialect(t, it["code"])}
        g["repetition"] = ["%s repeated in %d drafts (cap %d)" % (e, len(owners[e]), REP_CAP) for e in sorted(ents(t)) if len(owners[e]) > REP_CAP]
        h = human(t, g)
        g["human_review"] = h
        passed = all(not g[k] for k in ("source", "task", "spelling", "dialect", "repetition"))
        res.append({"id": it["id"], "code": it["code"], "passed": passed, "needs_human_review": bool(h), "gates": g})
    return res

def load_originals():
    out = []
    for f in sorted(glob.glob("public/work/el*.json")):
        d = json.load(open(f, encoding="utf-8"))
        if d.get("draft"): out.append({"id": d["id"], "code": d["code"], "task": d.get("task", ""), "text": d["draft"]})
    return out

def summarize(res):
    n = len(res)
    return {"n": n, "passed": sum(r["passed"] for r in res), "pass_pct": round(100 * sum(r["passed"] for r in res) / max(1, n), 1),
            "needs_human_review": sum(r["needs_human_review"] for r in res),
            "by_gate_fail": {k: sum(1 for r in res if r["gates"][k]) for k in ("source", "task", "spelling", "dialect", "repetition")}}

def main():
    orig = load_originals()
    tasks = {o["id"]: o["task"] for o in orig}
    out = {"generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "note": "بوابات جودة بقواعد فقط (v6.26): بلا استدعاءات نموذج، مسودات فقط", "sets": {}}
    r0 = run(orig); out["sets"]["work_originals"] = {"summary": summarize(r0), "results": r0}
    rp = "public/work-reviewed/index.json"
    if os.path.exists(rp):
        rv = json.load(open(rp, encoding="utf-8"))["items"]
        a = [{"id": x["id"], "code": x["code"], "task": tasks.get(x["id"], ""), "text": x["original"]} for x in rv]
        b = [{"id": x["id"], "code": x["code"], "task": tasks.get(x["id"], ""), "text": x["improved"]} for x in rv]
        ra, rb = run(a), run(b)
        out["sets"]["reviewed_original"] = {"summary": summarize(ra), "results": ra}
        out["sets"]["reviewed_improved"] = {"summary": summarize(rb), "results": rb}
    os.makedirs("public/work-reviewed", exist_ok=True)
    json.dump(out, open("public/work-reviewed/gates.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in out["sets"].items(): print(k, v["summary"])

if __name__ == "__main__":
    main()
