# Rewrite arms on the same fixed inputs (test split drafts from a generation run). Same generic prompt for both arms:
# it contains NO gate rules and NO evaluation criteria. usage: python3 arms.py <A|B> <gen_run_no> <rep_no> [--first N]
import os, sys, time, re, json
from common import *
arm, genrun, rep = sys.argv[1], sys.argv[2], sys.argv[3]
first = int(sys.argv[sys.argv.index("--first") + 1]) if "--first" in sys.argv else None
key = os.environ["GEMINI_API_KEY"]; fz = load("freeze.json"); model = fz["generator_model"]
sp = load("split.json"); src = {i["id"]: i for i in load("outputs/gen_r%s.json" % genrun)["items"]}
ids = [i for i in sp["test"] if src[i]["status"] == "ok" and src[i]["draft"]]
if first: ids = ids[:first]
PROMPT = "راجع النص التالي وحسّن صياغته وإملاءه وأسلوبه. لا تضف أي معلومة أو رقم أو اسم غير موجود في النص الأصلي. حافظ على سطر (عيب:) الأخير. اكتب النص المنقّح فقط.\n\nالمهمة الأصلية: %s\n\nالنص:\n%s"
out = []
if arm == "A":
    from typing import TypedDict
    from langgraph.graph import StateGraph, END
    class S(TypedDict):
        it: dict; text: str; calls: int; secs: float; ptok: int; otok: int; status: str; note: str; passes: int
    def rewrite(s):
        r = generate(model, PROMPT % (s["it"]["task"], s["it"]["draft"]) + s["note"], key, max_tokens=700, temperature=fz["generator_temperature"])
        return {"passes": s["passes"] + 1, "text": r["text"] or "", "calls": s["calls"] + r["attempts"], "secs": s["secs"] + r["seconds"], "ptok": s["ptok"] + r["prompt_tokens"], "otok": s["otok"] + r["output_tokens"], "status": r["status"]}
    NORM = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    TOK = r"\d+|[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"
    def verify(s):   # own simple check, not the evaluation scorer: did the rewrite add numbers or repo names absent from its input?
        extra = sorted(set(re.findall(TOK, s["text"].translate(NORM))) - set(re.findall(TOK, s["it"]["draft"].translate(NORM))))
        if extra and not s["note"]:
            return {"note": "\n\nملاحظة: النسخة السابقة أضافت عناصر غير موجودة في الأصل (%s). احذفها." % "، ".join(extra[:5])}
        return {}
    def route2(s): return "again" if (s["status"] == "ok" and s["note"] and s["passes"] < 2) else "end"   # at most one extra rewrite
    g = StateGraph(S); g.add_node("rewrite", rewrite); g.add_node("verify", verify); g.set_entry_point("rewrite")
    g.add_edge("rewrite", "verify"); g.add_conditional_edges("verify", route2, {"again": "rewrite", "end": END}); app = g.compile()
    for i in ids:
        r = app.invoke({"it": src[i], "text": "", "calls": 0, "secs": 0.0, "ptok": 0, "otok": 0, "status": "", "note": "", "passes": 0})
        out.append({"id": i, "text": r["text"], "status": r["status"], "calls": r["calls"], "seconds": round(r["secs"], 2), "prompt_tokens": r["ptok"], "output_tokens": r["otok"]}); print("A", i, r["status"], flush=True)
else:
    os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"; os.environ["OTEL_SDK_DISABLED"] = "true"
    from crewai import Agent, Task, Crew, LLM
    llm = LLM(model="gemini/" + model.split("/")[-1], api_key=key, max_tokens=700, temperature=fz["generator_temperature"])
    ag = Agent(role="مراجع", goal="يراجع النص ويعيد نسخة منقحة", backstory="مراجع دقيق للمحتوى العربي.", llm=llm, allow_delegation=False, verbose=False)
    for i in ids:
        time.sleep(6); t0 = time.time(); st = "ok"; txt = ""
        try:
            t = Task(description=PROMPT % (src[i]["task"], src[i]["draft"]), expected_output="النص المنقّح", agent=ag); cr = Crew(agents=[ag], tasks=[t], verbose=False); cr.kickoff()
            txt = t.output.raw if t.output else ""
        except Exception as e:
            st = "error_" + type(e).__name__
        um = getattr(cr, "usage_metrics", None) if st == "ok" else None
        out.append({"id": i, "text": txt, "status": st if txt else (st if st != "ok" else "empty"), "calls": getattr(um, "successful_requests", 1) if um else 0, "seconds": round(time.time() - t0, 2),
                    "prompt_tokens": getattr(um, "prompt_tokens", 0) if um else 0, "output_tokens": getattr(um, "completion_tokens", 0) if um else 0}); print("B", i, out[-1]["status"], flush=True)
save("outputs/arm_%s_g%s_r%s.json" % (arm, genrun, rep), {"arm": arm, "gen_run": genrun, "rep": rep, "model": model, "items": out})
