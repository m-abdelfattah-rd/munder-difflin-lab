#!/usr/bin/env python3
"""video_preflight.py - sanitized pre-publish checks for a draft video.

Reports only; never uploads or publishes anything. WARN-ONLY: exit 0 with
warnings listed; exit 1 only on hard errors (missing file, ffprobe failure).

Checks: duration range, resolution floor, audio stream present + mean volume,
optional cover image dimensions, title lint (length, ALL CAPS, hashtag/emoji
load, banned words from config). Thresholds configurable via CLI or JSON config.
Requires ffprobe + ffmpeg on PATH (preinstalled on GitHub ubuntu runners).
"""
import json, os, re, subprocess, sys, unicodedata

DEFAULTS = {
    "min_duration_s": 5, "max_duration_s": 900,
    "min_width": 1280, "min_height": 720,
    "min_mean_volume_db": -45.0,
    "title_min_len": 5, "title_max_len": 100, "title_max_hashtags": 3,
    "banned_words": [],
}

def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=index,codec_type,width,height",
                        "-of", "json", path],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return None

def mean_volume_db(path):
    r = subprocess.run(["ffmpeg", "-i", path, "-af", "volumedetect",
                        "-f", "null", "-"], capture_output=True, text=True, timeout=300)
    m = re.search(r"mean_volume:\s*(-?[\d.]+)\s*dB", r.stderr or "")
    return float(m.group(1)) if m else None

def emoji_count(s):
    return sum(1 for c in s if unicodedata.category(c) == "So")

def lint_title(title, cfg):
    warns = []
    t = (title or "").strip()
    if not (cfg["title_min_len"] <= len(t) <= cfg["title_max_len"]):
        warns.append("title length %d outside %d-%d" % (len(t), cfg["title_min_len"], cfg["title_max_len"]))
    letters = [c for c in t if c.isalpha() and c.isascii()]
    if letters and sum(1 for c in letters if c.isupper()) / len(letters) > 0.7:
        warns.append("title is mostly ALL CAPS")
    n_hash = t.count("#")
    if n_hash > cfg["title_max_hashtags"]:
        warns.append("title has %d hashtags (max %d)" % (n_hash, cfg["title_max_hashtags"]))
    if emoji_count(t) > 3:
        warns.append("title has heavy emoji use")
    low = t.lower()
    for w in cfg.get("banned_words", []):
        if w.lower() in low:
            warns.append("title contains banned word: %s" % w)
    return warns

def check_video(video, cfg):
    checks, hard = [], []
    if not os.path.isfile(video):
        return None, ["video file not found: %s" % video]
    p = probe(video)
    if not p:
        return None, ["ffprobe could not read: %s" % video]
    vs = next((s for s in p.get("streams", []) if s.get("codec_type") == "video"), None)
    au = next((s for s in p.get("streams", []) if s.get("codec_type") == "audio"), None)
    try:
        dur = float(p.get("format", {}).get("duration", 0))
    except (TypeError, ValueError):
        dur = 0.0
    if not (cfg["min_duration_s"] <= dur <= cfg["max_duration_s"]):
        checks.append("WARN duration %.1fs outside %d-%ds" % (dur, cfg["min_duration_s"], cfg["max_duration_s"]))
    if vs:
        w, h = vs.get("width", 0), vs.get("height", 0)
        if w < cfg["min_width"] or h < cfg["min_height"]:
            checks.append("WARN resolution %dx%d below %dx%d" % (w, h, cfg["min_width"], cfg["min_height"]))
    else:
        hard.append("no video stream found")
    if not au:
        checks.append("WARN no audio stream (silent video?)")
    else:
        mv = mean_volume_db(video)
        if mv is None:
            checks.append("WARN could not measure mean volume")
        elif mv < cfg["min_mean_volume_db"]:
            checks.append("WARN mean volume %.1f dB below %.1f dB (too quiet?)" % (mv, cfg["min_mean_volume_db"]))
    return {"duration_s": round(dur, 1),
            "resolution": "%dx%d" % (vs.get("width", 0), vs.get("height", 0)) if vs else None,
            "has_audio": bool(au)}, checks + hard

def check_cover(cover, cfg):
    warns = []
    if not cover:
        return None, ["no cover image provided"]
    if not os.path.isfile(cover):
        return None, ["cover file not found: %s" % cover]
    p = probe(cover)
    if not p:
        return None, ["ffprobe could not read cover: %s" % cover]
    vs = next((s for s in p.get("streams", []) if s.get("codec_type") == "video"), None)
    if not vs:
        return None, ["cover has no image stream"]
    w, h = vs.get("width", 0), vs.get("height", 0)
    if w < cfg["min_width"] or h < cfg["min_height"]:
        warns.append("WARN cover %dx%d below %dx%d" % (w, h, cfg["min_width"], cfg["min_height"]))
    return {"resolution": "%dx%d" % (w, h)}, warns

def run(video, title, cover, cfg):
    report = {"video": video, "hard_errors": [], "warnings": [], "title_warnings": [],
              "video_info": None, "cover_info": None}
    info, probs = check_video(video, cfg)
    report["video_info"] = info
    if info is None:
        report["hard_errors"] = probs
    else:
        report["warnings"] += probs
    cinfo, cwarn = check_cover(cover, cfg)
    report["cover_info"] = cinfo
    report["warnings"] += cwarn
    report["title_warnings"] = lint_title(title, cfg)
    return report

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--cover")
    ap.add_argument("--title", default="")
    ap.add_argument("--title-file")
    ap.add_argument("--config")
    ap.add_argument("--out")
    for k, v in DEFAULTS.items():
        if isinstance(v, (int, float)):
            ap.add_argument("--" + k.replace("_", "-"), type=type(v), default=None)
    a = ap.parse_args()
    cfg = dict(DEFAULTS)
    if a.config and os.path.isfile(a.config):
        cfg.update(json.load(open(a.config, encoding="utf-8")))
    for k in DEFAULTS:
        v = getattr(a, k, None)
        if v is not None:
            cfg[k] = v
    title = a.title
    if a.title_file and os.path.isfile(a.title_file):
        title = open(a.title_file, encoding="utf-8").read().strip()
    rep = run(a.video, title, a.cover, cfg)
    txt = json.dumps(rep, ensure_ascii=False, indent=1)
    print(txt)
    if a.out:
        json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sys.exit(1 if rep["hard_errors"] else 0)
