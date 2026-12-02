# Shared helpers for the eval harness. Only generation scripts make model calls; everything else is pure python.
import json, os, re, time, urllib.request, urllib.error, hashlib
ROOT = os.path.dirname(os.path.abspath(__file__))
API = "https://generativelanguage.googleapis.com/v1beta/"
def load(name): return json.load(open(os.path.join(ROOT, name), encoding="utf-8"))
def save(name, obj):
    p = os.path.join(ROOT, name); os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
def sha(path): return hashlib.sha256(open(path, "rb").read()).hexdigest()
def radar():
    return json.load(open(os.path.join(ROOT, "..", "public", "radar.json"), encoding="utf-8"))
def context():
    items = []
    for k, v in radar().get("teams", {}).items():
        if isinstance(v, list):
            for e in v[:4]:
                items.append("%s | %s | %s نجمة | %s" % (k, e.get("repo"), e.get("stars"), (e.get("description") or e.get("desc") or "")[:90]))
    return "\n".join(items[:16])
def http(url, body=None, key=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
    return json.load(urllib.request.urlopen(req, timeout=60))
def list_models(key):
    return http(API + "models?pageSize=200", key=key)["models"]
def flash_lite(key):
    c = []
    for m in list_models(key):
        mm = re.match(r"models/gemini-(\d+(?:\.\d+)?)-flash-lite$", m["name"])
        if mm and "generateContent" in m.get("supportedGenerationMethods", []): c.append((float(mm.group(1)), m["name"]))
    c.sort(reverse=True); return c[0][1]
def generate(model, prompt, key, max_tokens=600, temperature=None, spacing=6):
    """One model call with backoff on 429. Returns dict(text,status,seconds,prompt_tokens,output_tokens,attempts)."""
    gc = {"maxOutputTokens": max_tokens}
    if temperature is not None: gc["temperature"] = temperature
    t0 = time.time(); out = {"text": None, "status": "failed", "attempts": 0, "prompt_tokens": 0, "output_tokens": 0}
    for wait in (0, 20, 40):
        time.sleep(wait or spacing); out["attempts"] += 1
        try:
            r = http(API + "%s:generateContent" % model, {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gc}, key)
            out["text"] = r["candidates"][0]["content"]["parts"][0]["text"]
            um = r.get("usageMetadata", {}); out["prompt_tokens"] = um.get("promptTokenCount", 0); out["output_tokens"] = um.get("candidatesTokenCount", 0)
            out["status"] = "ok"; break
        except urllib.error.HTTPError as e:
            out["status"] = "http_%d" % e.code
            if e.code != 429: break
        except Exception as e:
            out["status"] = "error_" + type(e).__name__; break
    out["seconds"] = round(time.time() - t0, 2)
    return out
