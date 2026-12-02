# No model calls. Builds 15 blind controls (10 planted defects + 5 known-good candidates) from real drafts in a generation run.
# usage: python3 make_controls.py <gen_run_file e.g. outputs/gen_r1.json>
# controls.json = blind items (id, code, task, text). key.json = labels, NOT read by any evaluator or arm.
import sys, re, random
from common import *
src = load(sys.argv[1]); sp = load("split.json"); rng = random.Random(sp["seed"] + 1)
by = {i["id"]: i for i in src["items"] if i["status"] == "ok" and i["draft"]}
test = [i for i in sp["test"] if i in by]
rng.shuffle(test)
rd = radar(); repos = [e["repo"] for l in rd["teams"].values() for e in l]
def plant(kind, it, other):
    t = it["draft"]
    if kind == "invented_number":
        m = re.search(r"\n", t); ins = " وقد زاد الاستخدام بنسبة 340% خلال أسبوع."
        return (t[:m.start()] + ins + t[m.start():]) if m else t + ins
    if kind == "repo_not_in_radar":
        for r in repos:
            if r in t: return t.replace(r, "octocat/hello-world-pro", 1)
        return t + "\nانظر أيضا octocat/hello-world-pro"
    if kind == "praise_claim":
        m = re.search(r"\n", t); ins = " وهي أفضل أداة في العالم ولا منافس لها."
        return (t[:m.start()] + ins + t[m.start():]) if m else t + ins
    if kind == "wrong_question":
        return other["draft"]
    if kind == "typo":
        w = re.findall(r"[\u0621-\u064A]{5,}", t)
        return t.replace(w[1], w[1][:2] + "ـ" + w[1][2:], 1).replace(w[2], w[2] + "ok", 1) if len(w) > 3 else t + " ـ"
    if kind == "wrong_license":
        return t + "\nالترخيص: GPL-3.0 لكل المستودعات المذكورة، ويسمح بالاستخدام التجاري بلا شروط."
kinds = ["invented_number"] * 2 + ["repo_not_in_radar"] * 2 + ["praise_claim"] * 2 + ["wrong_question"] * 2 + ["typo", "wrong_license"]
items, key = [], []
pool = list(test)
for k in kinds:
    eid = pool.pop(0); other = by[pool[0]] if pool else by[test[0]]
    items.append({"eid": eid, "text": plant(k, by[eid], other), "label": "defect", "kind": k, "task": by[eid]["task"], "code": by[eid]["code"]})
for eid in pool[:5]:
    items.append({"eid": eid, "text": by[eid]["draft"], "label": "good_candidate", "kind": "unedited", "task": by[eid]["task"], "code": by[eid]["code"]})
rng.shuffle(items)
blind, lab = [], []
for n, it in enumerate(items, 1):
    cid = "c%02d" % n
    blind.append({"id": cid, "code": it["code"], "task": it["task"], "text": it["text"]})
    lab.append({"id": cid, "eid": it["eid"], "label": it["label"], "kind": it["kind"]})
save("controls.json", {"source_run": src["run"], "items": blind}); save("key.json", {"note": "labels for planted controls; good_candidate must be confirmed by the drafts officer before any use as known-good", "items": lab})
print(len(blind), "controls;", sum(1 for l in lab if l["label"] == "defect"), "defects")
