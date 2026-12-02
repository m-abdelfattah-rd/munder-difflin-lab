# Experiment 1c (v3: best-draft guard, tatweel and hype checks): LangGraph writer -> checker -> fixer loop (max 2 fixes). Gemini Flash-Lite, drafts only.
import json, os, re, time, datetime, urllib.request
from typing import TypedDict, List
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI

key = os.environ["GEMINI_API_KEY"]
req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": key})
ms = json.load(urllib.request.urlopen(req, timeout=30))["models"]
c = []
for m in ms:
    mm = re.match(r"models/gemini-(\d+(?:\.\d+)?)-flash-lite$", m["name"])
    if mm and "generateContent" in m.get("supportedGenerationMethods", []):
        c.append((float(mm.group(1)), m["name"].split("/")[1]))
c.sort(reverse=True)
MODEL = c[0][1]
llm = ChatGoogleGenerativeAI(model=MODEL, google_api_key=key, max_output_tokens=400, max_retries=2, temperature=0.2)
calls = {"n": 0, "in": 0, "out": 0}
MAXCALLS = 18

def ask(p):
    if calls["n"] >= MAXCALLS:
        raise SystemExit("call budget reached")
    time.sleep(6)
    r = llm.invoke(p)
    calls["n"] += 1
    um = getattr(r, "usage_metadata", None) or {}
    calls["in"] += um.get("input_tokens", 0); calls["out"] += um.get("output_tokens", 0)
    t = r.content
    if isinstance(t, list):
        t = "".join(x.get("text", "") if isinstance(x, dict) else str(x) for x in t)
    return t.strip()

HYPE = ["ثوانٍ", "ثواني", "ثانية", "مضمون", "الأفضل", "أفضل", "الأسرع", "بضغطة", "سحر", "100", "يخطف", "يضمن", "يخليك", "هيخليك", "أحلى"]
DIAC = re.compile(r"[\u064B-\u0652]")

def det_check(t):
    issues = []
    if re.search(r"[\u0600-\u06FF][A-Za-z]|[A-Za-z][\u0600-\u06FF]", t):
        issues.append("حرف لاتيني ملتصق بكلمة عربية")
    if re.search(r"[0-9\u0660-\u0669]", t):
        issues.append("فيه أرقام والمطلوب بدون أرقام")
    for h in HYPE:
        if h in t:
            issues.append("عبارة مبالغة غير مدعومة: " + h)
    for w in re.findall(r"[\u0600-\u06FF]+", DIAC.sub("", t)):
        if len(w) > 12:
            issues.append("كلمة طويلة يمكن أنها ملتصقة: " + w)
    if "\u0640" in t:
        issues.append("حرف تطويل غريب")
    if len(t.split()) > 50:
        issues.append("أكثر من 50 كلمة")
    return issues

class S(TypedDict):
    topic: str
    draft: str
    issues: List[str]
    history: List[dict]
    fixes: int
    done: bool
    best: str
    best_n: int

def writer(s):
    d = ask("اكتب منشوراً قصيراً (50 كلمة كحد أقصى) بالعربية المصرية البسيطة عن: %s. بدون أرقام وبدون مبالغة. اكتب المنشور فقط." % s["topic"])
    return {"draft": d, "fixes": 0, "history": [{"step": "write", "text": d}], "best": d, "best_n": 99}

def checker(s):
    iss = det_check(s["draft"])
    best, best_n = s["best"], s["best_n"]
    if len(iss) < best_n:
        best, best_n = s["draft"], len(iss)
    src = "deterministic"
    if not iss:
        v = ask("راجع المنشور: هل فيه ادعاء غير مدعوم أو وعد مبالغ فيه؟ لو لا، رد بكلمة OK فقط. لو نعم، اكتب المشكلة في سطر واحد.\n\n" + s["draft"])
        src = "llm"
        if v.strip().upper().startswith("OK"):
            iss = []
        else:
            iss = [v.split("\n")[0][:200]]
    h = s["history"] + [{"step": "check", "by": src, "issues": iss}]
    return {"issues": iss, "history": h, "done": not iss, "best": best, "best_n": best_n}

def fixer(s):
    d = ask("أعد كتابة المنشور وأصلح المشاكل التالية فقط، بدون أرقام وبدون مبالغة وبحد أقصى 50 كلمة، وراجع الإملاء والمسافات. اكتب المنشور فقط.\nالمشاكل: %s\n\nالمنشور:\n%s" % ("؛ ".join(s["issues"]), s["draft"]))
    return {"draft": d, "fixes": s["fixes"] + 1, "history": s["history"] + [{"step": "fix", "text": d}]}

def route(s):
    return "end" if s["done"] or s["fixes"] >= 2 else "fix"

g = StateGraph(S)
g.add_node("writer", writer); g.add_node("checker", checker); g.add_node("fixer", fixer)
g.set_entry_point("writer"); g.add_edge("writer", "checker")
g.add_conditional_edges("checker", route, {"end": END, "fix": "fixer"})
g.add_edge("fixer", "checker")
app = g.compile()
topics = ["أداة لتحويل الفيديو الطويل إلى مقاطع قصيرة", "طريقة لتنظيم أسبوع المذاكرة", "نصيحة لكتابة سيرة ذاتية أقصر"]
out = []
for t in topics:
    r = app.invoke({"topic": t, "draft": "", "issues": [], "history": [], "fixes": 0, "done": False, "best": "", "best_n": 99})
    out.append({"topic": t, "final": r["draft"] if r["done"] else r["best"], "status": "passed" if r["done"] else "needs_human_review", "passed": r["done"], "fixes": r["fixes"], "remaining_issues": r["issues"], "history": r["history"]})
os.makedirs("public/exp", exist_ok=True)
json.dump({"experiment": "langgraph_v3_best_guard", "model": MODEL, "at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "calls": calls, "passed": sum(1 for o in out if o["passed"]), "of": len(out), "results": out}, open("public/exp/langgraph3.json", "w"), ensure_ascii=False, indent=1)
print("ok", MODEL, calls, [o["passed"] for o in out])
