# No model calls. Packs evaluation items with random blind ids so evaluators never see arm / control / gate information.
# usage: python3 make_blind.py <out_prefix> <gen_run_no> [--controls] [--arms A,B] [--rep 1]
# writes outputs/<prefix>_blind.json (what the evaluator sees) and outputs/<prefix>_map.json (blind_id -> source; never given to an evaluator).
import sys, random
from common import *
prefix, genrun = sys.argv[1], sys.argv[2]; fz = load("freeze.json"); rng = random.Random(fz["seed"] + 3)
rep = sys.argv[sys.argv.index("--rep") + 1] if "--rep" in sys.argv else "1"
src = {i["id"]: i for i in load("outputs/gen_r%s.json" % genrun)["items"]}; sp = load("split.json"); rows = []
for eid in sp["test"]:
    if src[eid]["status"] == "ok" and src[eid]["draft"]: rows.append({"origin": "baseline", "eid": eid, "task": src[eid]["task"], "code": src[eid]["code"], "text": src[eid]["draft"], "source": src[eid]["draft"]})
for arm in (sys.argv[sys.argv.index("--arms") + 1].split(",") if "--arms" in sys.argv else []):
    for it in load("outputs/arm_%s_g%s_r%s.json" % (arm, genrun, rep))["items"]:
        if it["text"]: rows.append({"origin": "arm_" + arm, "eid": it["id"], "task": src[it["id"]]["task"], "code": src[it["id"]]["code"], "text": it["text"], "source": src[it["id"]]["draft"]})
if "--controls" in sys.argv:
    kk = {i["id"]: i for i in load("key.json")["items"]}
    for it in load("controls.json")["items"]:
        rows.append({"origin": "control:" + kk[it["id"]]["label"] + ":" + kk[it["id"]]["kind"], "eid": kk[it["id"]]["eid"], "task": it["task"], "code": it["code"], "text": it["text"], "source": ""})
rng.shuffle(rows); blind, mp = [], []
for n, r in enumerate(rows, 1):
    b = "x%03d" % n; blind.append({"blind_id": b, "task": r["task"], "code": r["code"], "text": r["text"], "source": r["source"], "id": b})
    mp.append({"blind_id": b, "origin": r["origin"], "eid": r["eid"]})
save("outputs/%s_blind.json" % prefix, {"items": blind}); save("outputs/%s_map.json" % prefix, {"items": mp}); print(len(blind), "items")
