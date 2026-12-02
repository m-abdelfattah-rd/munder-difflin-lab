# Experiment 1: LangGraph writer -> reviewer pair, Gemini Flash-Lite, drafts only.
import json, os, re, time, datetime, urllib.request
from typing import TypedDict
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
llm = ChatGoogleGenerativeAI(model=MODEL, google_api_key=key, max_output_tokens=500, max_retries=2)
calls = {"n": 0, "in": 0, "out": 0}

def ask(p):
    time.sleep(6)
    r = llm.invoke(p)
    calls["n"] += 1
    um = getattr(r, "usage_metadata", None) or {}
    calls["in"] += um.get("input_tokens", 0); calls["out"] += um.get("output_tokens", 0)
    c = r.content
    if isinstance(c, list):
        return "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in c)
    return c

class S(TypedDict):
    topic: str
    draft: str
    review: str

def writer(s):
    return {"draft": ask("اكتب منشوراً قصيراً (50 كلمة كحد أقصى) بالعربية المصرية البسيطة عن: %s. لا تخترع أرقاماً." % s["topic"])}

def reviewer(s):
    return {"review": ask("راجع هذا المنشور في سطرين: هل فيه ادعاء غير مدعوم أو عبارة عامة؟ اقترح تعديلاً واحداً.\n\n" + s["draft"])}

g = StateGraph(S)
g.add_node("writer", writer); g.add_node("reviewer", reviewer)
g.set_entry_point("writer"); g.add_edge("writer", "reviewer"); g.add_edge("reviewer", END)
app = g.compile()
topics = ["أداة لتحويل الفيديو الطويل إلى مقاطع قصيرة", "طريقة لتنظيم أسبوع المذاكرة", "نصيحة لكتابة سيرة ذاتية أقصر"]
out = []
for t in topics:
    r = app.invoke({"topic": t, "draft": "", "review": ""})
    out.append(r)
os.makedirs("public/exp", exist_ok=True)
json.dump({"experiment": "langgraph_writer_reviewer", "model": MODEL, "at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "calls": calls, "pairs": out}, open("public/exp/langgraph.json", "w"), ensure_ascii=False, indent=1)
print("ok", MODEL, calls)
