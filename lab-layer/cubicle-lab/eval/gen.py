# Generator: same prompt as element-work.yml, one full regeneration of the 30 drafts (30 model calls). usage: python3 gen.py <run_no>
import os, sys, datetime
from common import *
from elements import E
run = sys.argv[1]; key = os.environ["GEMINI_API_KEY"]
fz = load("freeze.json"); model = fz["generator_model"]
ctx = context(); out = []; t = datetime.datetime.now(datetime.timezone.utc).isoformat()
for eid, code, name, task in E:
    prompt = "أنت %s في مكتب رئاسي. اكتب بالعربية البسيطة فقط اعتماداً على البيانات أدناه، ولا تخترع أرقاماً أو حقائق غير موجودة فيها. المهمة: %s\nأنهِ بسطر واحد يبدأ بـ(عيب:) يذكر حدّاً صريحاً في إجابتك.\n\nالبيانات (رادار GitHub):\n%s" % (name, task, ctx)
    r = generate(model, prompt, key, max_tokens=600, temperature=fz["generator_temperature"])
    out.append({"id": eid, "code": code, "name": name, "task": task, "draft": r["text"], "status": r["status"], "seconds": r["seconds"], "attempts": r["attempts"], "prompt_tokens": r["prompt_tokens"], "output_tokens": r["output_tokens"]})
    print(eid, r["status"], flush=True)
    if r["status"] == "http_429": break
save("outputs/gen_r%s.json" % run, {"run": run, "model": model, "at": t, "items": out})
