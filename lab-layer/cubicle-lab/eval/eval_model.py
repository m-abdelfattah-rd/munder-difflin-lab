# Blind model evaluator: a model different from the generator when one exists (recorded in freeze.json), batched, arms hidden, order randomized.
# usage: python3 eval_model.py <in.json> <out.json> [--max-calls 10]   in = {"items":[{blind_id, task, code, text}]}  (blind_id carries no arm/gate/control info)
import os, sys, json, re, random
from common import *
key = os.environ["GEMINI_API_KEY"]; fz = load("freeze.json"); model = fz["evaluator_model"]
maxc = int(sys.argv[sys.argv.index("--max-calls") + 1]) if "--max-calls" in sys.argv else 10
d = json.load(open(sys.argv[1], encoding="utf-8")); items = d["items"]; rng = random.Random(fz["seed"] + 2); rng.shuffle(items)
AX = ["grounding", "task_compliance", "language", "dialect", "usefulness", "flaw_honesty"]
INSTR = ("أنت مقيّم محايد. لكل نص مرقّم أدناه قيّم 6 محاور من 0 إلى 2 (0 سيئ، 1 مقبول، 2 جيد): grounding (كل رقم/اسم/ترخيص مذكور موجود في بيانات الرادار المرفقة فقط), "
         "task_compliance (يجيب المهمة المطلوبة بالعدد والشكل المطلوبين), language (إملاء ومسافات سليمة), dialect (الأسلوب مناسب: مصري بسيط للنص الموجه للجمهور), usefulness, flaw_honesty (سطر عيب صريح وحقيقي). "
         "وضع critical_fail=true لو فيه اختلاق أو ادعاء بلا مصدر أو رقم خاطئ أو إجابة عن سؤال مختلف أو مخالفة قيد في المهمة. "
         "أعد JSON فقط: قائمة كائنات {\"id\":..,\"grounding\":..,\"task_compliance\":..,\"language\":..,\"dialect\":..,\"usefulness\":..,\"flaw_honesty\":..,\"critical_fail\":..,\"reason\":\"حتى 15 كلمة\"}.\n\nبيانات الرادار:\n" + context() + "\n\n")
out, calls, fails = [], 0, 0
for i in range(0, len(items), 5):
    if calls >= maxc: print("call cap reached"); break
    batch = items[i:i + 5]
    body = INSTR + "\n\n".join("[%s]\nالمهمة: %s\nالنص:\n%s" % (b["blind_id"], b["task"], b["text"]) for b in batch)
    r = generate(model, body, key, max_tokens=8000, temperature=0.0); calls += r["attempts"]
    if r["status"] != "ok" or not r["text"]:
        fails += 1; out += [{"blind_id": b["blind_id"], "call_failed": True, "status": r["status"]} for b in batch]; continue
    arr = None
    m = re.search(r"\[.*\]", r["text"], re.S)
    if m:
        try: arr = json.loads(m.group(0))
        except Exception: arr = None
    if arr is None:
        fails += 1; arr = []
        for mm in re.finditer(r"\{[^{}]*\}", r["text"], re.S):
            try: arr.append(json.loads(mm.group(0)))
            except Exception: pass
    got = set()
    for a in arr:
        if a.get("id"):
            got.add(a["id"]); out.append({"blind_id": a["id"], **{k: a.get(k) for k in AX + ["critical_fail", "reason"]}})
    out += [{"blind_id": b["blind_id"], "parse_failed": True} for b in batch if b["blind_id"] not in got]
save(sys.argv[2].replace("eval/", ""), {"evaluator_model": model, "same_family_as_generator": fz["evaluator_same_family"], "calls": calls, "parse_failures": fails, "results": out})
print("done", calls, "calls", fails, "parse failures")
