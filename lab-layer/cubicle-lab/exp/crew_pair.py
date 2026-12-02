# Experiment 2: CrewAI writer -> reviewer crew, Gemini Flash-Lite via litellm, drafts only, 2 topics.
import json, os, re, time, datetime, urllib.request
os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"; os.environ["OTEL_SDK_DISABLED"] = "true"
from crewai import Agent, Task, Crew, LLM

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
llm = LLM(model="gemini/" + MODEL, api_key=key, max_tokens=400, temperature=0.2)
writer = Agent(role="كاتب محتوى", goal="يكتب منشورات قصيرة بالعربية المصرية بدون أرقام ولا مبالغة", backstory="كاتب محتوى مختصر وصادق.", llm=llm, allow_delegation=False, verbose=False)
reviewer = Agent(role="مراجع", goal="يراجع الادعاءات غير المدعومة والإملاء ويعيد النص المصحح", backstory="مراجع دقيق.", llm=llm, allow_delegation=False, verbose=False)
topics = ["أداة لتحويل الفيديو الطويل إلى مقاطع قصيرة", "طريقة لتنظيم أسبوع المذاكرة"]
out = []; usage = {"calls": 0, "prompt": 0, "completion": 0}
for t in topics:
    time.sleep(6)
    t1 = Task(description="اكتب منشورا قصيرا (50 كلمة كحد أقصى) بالعربية المصرية عن: %s. بدون أرقام وبدون مبالغة. اكتب المنشور فقط." % t, expected_output="منشور قصير", agent=writer)
    t2 = Task(description="راجع المنشور السابق: احذف أي ادعاء غير مدعوم أو مبالغة وصحح الإملاء والمسافات. اكتب النسخة النهائية فقط.", expected_output="نسخة نهائية قصيرة", agent=reviewer, context=[t1])
    cr = Crew(agents=[writer, reviewer], tasks=[t1, t2], verbose=False)
    r = cr.kickoff()
    um = getattr(cr, "usage_metrics", None)
    if um:
        usage["calls"] += getattr(um, "successful_requests", 0); usage["prompt"] += getattr(um, "prompt_tokens", 0); usage["completion"] += getattr(um, "completion_tokens", 0)
    out.append({"topic": t, "draft": t1.output.raw if t1.output else "", "final": t2.output.raw if t2.output else str(r)})
os.makedirs("public/exp", exist_ok=True)
json.dump({"experiment": "crewai_writer_reviewer", "model": MODEL, "at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "usage": usage, "results": out}, open("public/exp/crewai.json", "w"), ensure_ascii=False, indent=1)
print("ok", MODEL, usage)
