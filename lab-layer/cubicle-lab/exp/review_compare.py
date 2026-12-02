# Reviewer comparison on the SAME inputs: LangGraph (gate-checker loop, max 2 fixes) vs CrewAI (single reviewer agent).
# Inputs: lab drafts that fail the v6.26 gates (up to 10). Gemini Flash-Lite only, 6s spacing, drafts only.
import json, os, re, sys, time, datetime, urllib.request
sys.path.insert(0, "exp")
import gates
KEY = os.environ["GEMINI_API_KEY"]
ms = json.load(urllib.request.urlopen(urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": KEY}), timeout=30))["models"]
c = []
for m in ms:
    mm = re.match(r"models/gemini-(\d+(?:\.\d+)?)-flash-lite$", m["name"])
    if mm and "generateContent" in m.get("supportedGenerationMethods", []): c.append((float(mm.group(1)), m["name"].split("/")[1]))
c.sort(reverse=True); MODEL = c[0][1]
orig = gates.load_originals()
res = gates.run(orig); byid = {o["id"]: o for o in orig}
failing = [r for r in res if not r["passed"]][:10]
inputs = [byid[r["id"]] for r in failing]
RULE = ("أعد كتابة النص التالي كنسخة مراجعة: صحح الإملاء وأضف مسافة بين الحروف العربية واللاتينية، لا تضف أي رقم أو اسم مستودع أو ترخيص غير موجود في النص، "
        "لا تبالغ، واكتب بالعربية المصرية المبسطة لو النص موجه للجمهور، وحافظ على سطر العيب في النهاية. اكتب النص المصحح فقط.\n\n")
calls = {"langgraph": 0, "crewai": 0}

def gate_issues(it, text):
    r = gates.run([{"id": it["id"], "code": it["code"], "task": it["task"], "text": text}])[0]
    return [k + ": " + "; ".join(v) for k, v in r["gates"].items() if v and k != "human_review"], r

# ---- A: LangGraph
from typing import TypedDict, List
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
llm = ChatGoogleGenerativeAI(model=MODEL, google_api_key=KEY, max_output_tokens=900, max_retries=2, temperature=0.2)
def ask(p):
    time.sleep(6); r = llm.invoke(p); calls["langgraph"] += 1
    t = r.content
    if isinstance(t, list): t = "".join(x.get("text", "") if isinstance(x, dict) else str(x) for x in t)
    return t.strip()
class S(TypedDict):
    it: dict; text: str; issues: List[str]; fixes: int; best: str; best_n: int
def check(s):
    iss, _ = gate_issues(s["it"], s["text"]); best, bn = s["best"], s["best_n"]
    if len(iss) < bn: best, bn = s["text"], len(iss)
    return {"issues": iss, "best": best, "best_n": bn}
def fix(s):
    p = RULE + ("مشاكل مرصودة يجب إصلاحها: " + " | ".join(s["issues"]) + "\n\n" if s["issues"] else "") + s["text"]
    return {"text": ask(p), "fixes": s["fixes"] + 1}
route = lambda s: "end" if not s["issues"] or s["fixes"] >= 3 else "fix"
g = StateGraph(S); g.add_node("check", check); g.add_node("fix", fix); g.set_entry_point("fix")
g.add_edge("fix", "check"); g.add_conditional_edges("check", route, {"end": END, "fix": "fix"}); app = g.compile()
A = {}
for it in inputs:
    r = app.invoke({"it": it, "text": it["text"], "issues": [], "fixes": 0, "best": it["text"], "best_n": 99})
    A[it["id"]] = {"final": r["best"], "fixes": r["fixes"]}
    print("lg", it["id"], r["fixes"], flush=True)

# ---- B: CrewAI
os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"; os.environ["OTEL_SDK_DISABLED"] = "true"
from crewai import Agent, Task, Crew, LLM
cl = LLM(model="gemini/" + MODEL, api_key=KEY, max_tokens=900, temperature=0.2)
rev = Agent(role="مراجع", goal="يراجع النص ويعيد نسخة مصححة", backstory="مراجع دقيق للمحتوى العربي.", llm=cl, allow_delegation=False, verbose=False)
B = {}
for it in inputs:
    time.sleep(6)
    t = Task(description=RULE + it["text"], expected_output="النص المصحح", agent=rev)
    cr = Crew(agents=[rev], tasks=[t], verbose=False); cr.kickoff()
    um = getattr(cr, "usage_metrics", None); calls["crewai"] += getattr(um, "successful_requests", 1) if um else 1
    B[it["id"]] = {"final": t.output.raw if t.output else ""}
    print("crew", it["id"], flush=True)

def score(M):
    out = []
    for it in inputs:
        txt = M[it["id"]]["final"]; iss, r = gate_issues(it, txt)
        out.append({"id": it["id"], "passed": r["passed"], "needs_human_review": r["needs_human_review"], "issues": iss})
    return {"passed": sum(o["passed"] for o in out), "of": len(out), "pass_pct": round(100 * sum(o["passed"] for o in out) / len(out), 1), "needs_human_review": sum(o["needs_human_review"] for o in out), "results": out}
rep = {"experiment": "reviewer_compare", "model": MODEL, "at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "inputs": [i["id"] for i in inputs],
       "baseline_failing": len(inputs), "calls": calls, "langgraph": score(A), "crewai": score(B),
       "outputs": {i["id"]: {"input": i["text"], "langgraph": A[i["id"]]["final"], "crewai": B[i["id"]]["final"]} for i in inputs}}
os.makedirs("public/exp", exist_ok=True)
json.dump(rep, open("public/exp/review_compare.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("LG", rep["langgraph"]["passed"], "/", len(inputs), "CREW", rep["crewai"]["passed"], "/", len(inputs), calls)
