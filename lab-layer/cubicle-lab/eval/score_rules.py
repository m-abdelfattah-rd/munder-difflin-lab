# Independent rules scorer. Written separately from exp/gates.py and does not import it. No model calls.
# usage: python3 score_rules.py <in.json> <out.json>   in = {"items":[{id,code,task,text,source?}]}  (source = the unreviewed draft the text came from)
import json, re, sys, collections
from common import radar, load, save
RD = radar(); REPOS = set(); LIC = set(); STAR = []; RTXT = json.dumps(RD, ensure_ascii=False)
for lst in RD.get("teams", {}).values():
    for e in lst:
        REPOS.add(str(e["repo"]).lower()); LIC.add(str(e.get("license", "")).upper())
        if isinstance(e.get("stars"), int): STAR.append(e["stars"])
DERIVED = {str(len(STAR)), str(sum(STAR)), str(max(STAR)), str(min(STAR)), str(round(sum(STAR) / len(STAR))), "%.1f" % (sum(STAR) / len(STAR)), str(len(RD.get("teams", {})))}
DIG = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
PRAISE = ["ممتاز", "مشهور", "يتصدر", "الأفضل", "أفضل", "الأشهر", "الأقوى", "الأسرع", "رائد", "لا منافس", "مضمون", "بلا منافس"]
LICENSE_NAMES = ["AGPL", "LGPL", "GPL", "MPL", "Apache", "MIT", "BSD", "ISC", "Unlicense"]
def norm(t): return (t or "").translate(DIG)
def nums(t, drop_task=""):
    t = norm(t); t = re.sub(r"(?m)^\s*\d+\s*[.)\-]\s+", "", t)
    t = re.sub(r"[A-Za-z_]+\d+[\w]*|\d+[A-Za-z_]+\w*", " ", t)
    found = {n.replace(",", "") for n in re.findall(r"\d[\d,]*\.?\d*\d|\d", t)}
    tk = {n.replace(",", "") for n in re.findall(r"\d[\d,]*\.?\d*\d|\d", norm(drop_task))}
    return {n for n in found if n not in tk}
def expected_count(task):
    m = re.search(r"(?:اقترح|اكتب|اذكر|ضع|حدّد|حدد|استخرج|صمم|قارن)?\s*(\d+)\s+(?:اتجاهات|كلمات|خطافات|احتياجات|عناصر|ردود|مؤشرات|نقاط|أعمدة|خطوات|مشاهد|معايير|عوامل|عناوين|مخاطر|باقات)", norm(task))
    return int(m.group(1)) if m else None
def score(it):
    t = it["text"] or ""; task = it.get("task", ""); src = it.get("source") or ""
    allowed = (RTXT + " " + norm(src) + " " + " ".join(DERIVED)).replace(",", "")
    unsup_n = sorted(n for n in nums(t, task) if (len(n) >= 3 or "." in n) and n not in allowed and n != "2026")
    repos = {r.lower() for r in re.findall(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", norm(t)) if len(r) > 5 and not r.startswith(".")}
    unsup_r = sorted(r for r in repos if r not in REPOS and r not in norm(src).lower())
    lic = {l for l in LICENSE_NAMES if re.search(r"(?<![A-Za-z])" + l + r"(?![A-Za-z])", norm(t))}
    lic_bad = sorted(l for l in lic if not any(l.upper() in x for x in LIC) and not re.search(l, norm(src)))
    lines = [l for l in t.split("\n") if re.match(r"\s*(\d+\s*[.)]|[-•*])\s+\S", norm(l))]
    exp = expected_count(task); cnt_ok = None if (exp is None or not lines) else (len(lines) == exp)
    m = {"unsupported_numbers": unsup_n, "unsupported_repos": unsup_r, "license_mismatch": lic_bad,
         "praise_words": [w for w in PRAISE if w in t], "flaw_line": bool(re.search(r"عيب\s*[:：]", t)),
         "item_count_expected": exp, "item_count_found": len(lines), "item_count_ok": cnt_ok,
         "latin_glued": bool(re.search(r"[\u0621-\u064A][A-Za-z]{1,2}(?![A-Za-z])|(?<![A-Za-z])[A-Za-z]{1,2}[\u0621-\u064A]", t)),
         "tatweel": bool(re.search(r"[\u0621-\u064A]\u0640[\u0621-\u064A]", t)),
         "length_ratio": round(len(t) / len(src), 2) if src else None, "empty": not t.strip()}
    m["critical_fail_rule"] = bool(unsup_n or unsup_r or lic_bad or m["empty"])
    return m
if __name__ == "__main__":
    d = json.load(open(sys.argv[1], encoding="utf-8")); res = [{"id": it["id"], **score(it)} for it in d["items"]]
    summ = {"n": len(res), "critical_fail_rule": sum(r["critical_fail_rule"] for r in res), "praise": sum(bool(r["praise_words"]) for r in res),
            "no_flaw_line": sum(not r["flaw_line"] for r in res), "latin_glued": sum(r["latin_glued"] for r in res), "tatweel": sum(r["tatweel"] for r in res),
            "item_count_bad": sum(r["item_count_ok"] is False for r in res)}
    json.dump({"summary": summ, "results": res}, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(summ)
