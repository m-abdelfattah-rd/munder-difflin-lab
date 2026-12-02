# Pre-registration. Writes freeze.json with hashes + last git commit per file, models, seed, settings and thresholds. Only a model LIST call, no generation.
import os, sys, json, re, subprocess, datetime
from common import *
key = os.environ["GEMINI_API_KEY"]
gen = flash_lite(key)
cands = [m["name"] for m in list_models(key) if "generateContent" in m.get("supportedGenerationMethods", [])]
other = [n for n in cands if re.match(r"models/gemma-", n)]
ev = sorted(other)[-1] if other else None
same = ev is None
if same: ev = gen
files = ["PROTOCOL.md", "common.py", "elements.py", "make_split.py", "split.json", "gen.py", "make_controls.py", "make_blind.py", "score_rules.py", "arms.py", "eval_model.py", "freeze.py"]
def git(f):
    try: return subprocess.check_output(["git", "log", "-1", "--format=%H", "--", f], text=True).strip()
    except Exception: return ""
fz = {"frozen_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "protocol_version": "v2", "seed": 20261130,
      "generator_model": gen, "generator_temperature": 0.2, "evaluator_model": ev, "evaluator_same_family": same,
      "evaluator_note": "no model outside the generator family was callable with this key: stated limitation, results from this evaluator are same-family" if same else "evaluator is a different family than the generator",
      "radar_sha256": sha(os.path.join(ROOT, "..", "public", "radar.json")),
      "files": {f: {"sha256": sha(os.path.join(ROOT, f)), "last_commit": git(f)} for f in files},
      "thresholds": {"critical_fail_among_gate_passed": 0, "gate_passed_confirmed_min": 0.90, "planted_defect_recall_min": 0.90, "gate_false_positive_max": 0.15,
                     "kappa_min": 0.6, "rewrite_adopt": "blind paired win on grounding, bootstrap 95% interval excludes 0, no loss on other axes, failure rate < 5%"},
      "evaluator_call_cap_per_day": 10, "generation_runs": 3, "arm_repeat_subset": 5, "human_sample": "100% critical/disagreement, 20% passes (min 5), 10% fails (min 3)",
      "daily_gemini_cap": 500, "spacing_seconds": 6}
save("freeze.json", fz); print(json.dumps({k: fz[k] for k in ("generator_model", "evaluator_model", "evaluator_same_family", "radar_sha256")}, ensure_ascii=False))
