#!/usr/bin/env python3
"""jobs_feed.py - fetch free public job feeds, normalize metadata, dedup, flag staleness.

Metadata only: title, company, url, location, date, source, tags.
No applications, no personal data, no CVs. Config-driven via ci/jobs_feeds.json.
Stdlib only.
"""
import json, os, re, sys, time, urllib.request, urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode

UA = "jobs-feed-bot/1.0 (metadata-only aggregator)"
TRACKING_PARAMS = re.compile(r"^(utm_|fbclid|gclid|ref$|ref_src|mc_)", re.I)

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def canon_url(url):
    """Canonicalize URL for dedup: lowercase host, strip tracking params, drop fragment."""
    if not url:
        return ""
    p = urlparse(url.strip())
    host = p.netloc.lower()
    path = re.sub(r"/+$", "", p.path)
    qs = [(k, v) for k, v in parse_qsl(p.query) if not TRACKING_PARAMS.match(k)]
    return urlunparse((p.scheme.lower() or "https", host, path, "", urlencode(sorted(qs)), ""))

def parse_date(raw):
    if not raw:
        return None
    s = str(raw).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S",
                "%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S %Z", "%Y-%m-%d"):
        try:
            d = datetime.strptime(s, fmt)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            continue
    try:  # epoch seconds
        return datetime.fromtimestamp(int(s), tz=timezone.utc)
    except (ValueError, TypeError, OSError):
        return None

def norm_item(title, company, url, location, date, source, tags=None):
    return {"title": (title or "").strip(), "company": (company or "").strip(),
            "url": (url or "").strip(), "location": (location or "").strip(),
            "date_posted": date.isoformat() if date else None,
            "source": source, "tags": tags or []}

def parse_remoteok(data, source):
    out = []
    for j in data[1:] if isinstance(data, list) else []:  # first element is legal notice
        out.append(norm_item(j.get("position"), j.get("company"), j.get("url"),
                             j.get("location") or "Remote", parse_date(j.get("date")),
                             source, j.get("tags") or []))
    return out

def parse_remotive(data, source):
    out = []
    for j in (data or {}).get("jobs", []):
        out.append(norm_item(j.get("title"), j.get("company_name"), j.get("url"),
                             j.get("candidate_required_location") or "Remote",
                             parse_date(j.get("publication_date")), source,
                             [j.get("category")] if j.get("category") else []))
    return out

def parse_arbeitnow(data, source):
    out = []
    for j in (data or {}).get("data", []):
        tags = list(j.get("tags") or [])
        if j.get("visa_sponsorship"):
            tags.append("visa-sponsorship")
        if j.get("remote"):
            tags.append("remote")
        out.append(norm_item(j.get("title"), j.get("company_name"), j.get("url"),
                             j.get("location"), parse_date(j.get("created_at")), source, tags))
    return out

def parse_rss(xml_bytes, source):
    out = []
    root = ET.fromstring(xml_bytes)
    # RSS 2.0 items and Atom entries
    for it in root.findall(".//item"):
        def txt(tag):
            e = it.find(tag)
            return (e.text or "") if e is not None else ""
        out.append(norm_item(txt("title"), txt("company") or "", txt("link"),
                             txt("region") or txt("location"), parse_date(txt("pubDate")), source))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    for en in root.findall(".//a:entry", ns):
        def txt(tag):
            e = en.find("a:" + tag, ns)
            return (e.text or "") if e is not None else ""
        link = ""
        for l in en.findall("a:link", ns):
            if l.get("rel") in (None, "alternate"):
                link = l.get("href", "")
        out.append(norm_item(txt("title"), "", link, "", parse_date(txt("published") or txt("updated")), source))
    return out

PARSERS = {"remoteok": parse_remoteok, "remotive": parse_remotive,
           "arbeitnow": parse_arbeitnow, "rss": parse_rss}

def matches_any(text, keywords):
    t = text.lower()
    return any(k.lower() in t for k in keywords)

def location_class(location, prio):
    loc = (location or "").lower()
    for cls in ("gulf", "germany", "egypt", "english_abroad"):
        if matches_any(loc, prio.get(cls, [])):
            return cls
    if matches_any(loc, prio.get("remote", [])):
        return "remote"
    return "other"

def run(cfg_path, out_path, check_links=False, max_link_checks=40, verbose=True):
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    inc = cfg.get("include_keywords", [])
    exc = cfg.get("exclude_keywords", [])
    rdn = cfg.get("rank_down_keywords", [])
    prio = cfg.get("location_priorities", {})
    stale_days = int(cfg.get("staleness_days", 30))
    items, errors = [], {}
    for feed in cfg.get("feeds", []):
        name, fmt = feed["name"], feed.get("format", "rss")
        try:
            raw = fetch(feed["url"])
            parsed = PARSERS[fmt](json.loads(raw) if fmt != "rss" else raw, name)
            items.extend(parsed)
            if verbose:
                print("feed %s: %d items" % (name, len(parsed)))
        except Exception as e:
            errors[name] = "%s: %s" % (type(e).__name__, e)
            print("feed %s FAILED: %s" % (name, errors[name]), file=sys.stderr)
    # dedup by canonical URL
    seen, deduped = {}, []
    for it in items:
        c = canon_url(it["url"]) or it["url"]
        if not c or c in seen:
            continue
        seen[c] = True
        it["canonical_url"] = c
        deduped.append(it)
    # filter
    kept, dropped = [], {"no_match": 0, "excluded": 0}
    for it in deduped:
        blob = " ".join([it["title"], it["company"], " ".join(it["tags"]), it["location"]])
        if exc and matches_any(blob, exc):
            dropped["excluded"] += 1
            continue
        if inc and not matches_any(blob, inc):
            dropped["no_match"] += 1
            continue
        it["location_class"] = location_class(it["location"], prio)
        it["rank_down"] = bool(rdn and matches_any(blob, rdn))
        kept.append(it)
    # staleness
    cutoff = datetime.now(timezone.utc) - timedelta(days=stale_days)
    stale = 0
    for it in kept:
        d = parse_date(it["date_posted"]) if it["date_posted"] else None
        it["stale"] = bool(d and d < cutoff)
        stale += 1 if it["stale"] else 0
    kept.sort(key=lambda x: x["date_posted"] or "", reverse=True)
    # optional bounded liveness check
    link_status = {}
    if check_links:
        for it in kept[:max_link_checks]:
            try:
                req = urllib.request.Request(it["url"], method="HEAD",
                                             headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=15) as r:
                    link_status[it["canonical_url"]] = r.status
            except urllib.error.HTTPError as e:
                link_status[it["canonical_url"]] = e.code
            except Exception as e:
                link_status[it["canonical_url"]] = type(e).__name__
            time.sleep(1)
        for it in kept:
            s = link_status.get(it["canonical_url"])
            if s is not None:
                it["link_status"] = s
                it["closed_link"] = s in (404, 410)
    prio_order = {"gulf": 0, "germany": 1, "english_abroad": 2, "remote": 3, "egypt": 4, "other": 5}
    # newest first within each group; rank_down roles (e.g. SOC: user has no SOC
    # experience, prefers offensive/GRC) sink below other roles in the same feed
    fresh = sorted((i for i in kept if not i["stale"]),
                   key=lambda x: x["date_posted"] or "", reverse=True)
    shortlist = sorted(fresh, key=lambda x: (1 if x.get("rank_down") else 0,
                                             prio_order.get(x.get("location_class"), 5)))
    out = {"generated_at": datetime.now(timezone.utc).isoformat(),
           "counts": {"fetched": len(items), "deduped": len(deduped), "kept": len(kept),
                      "stale": stale, "dropped": dropped},
           "feed_errors": errors,
           "jobs": kept,
           "shortlist_urls": [i["canonical_url"] for i in shortlist[:50]]}
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("jobs.json written: %s | fetched=%d deduped=%d kept=%d stale=%d errors=%d"
          % (out_path, len(items), len(deduped), len(kept), stale, len(errors)))
    return 0 if not errors or kept else 1

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="ci/jobs_feeds.json")
    ap.add_argument("--out", default="public/jobs.json")
    ap.add_argument("--check-links", action="store_true")
    ap.add_argument("--max-link-checks", type=int, default=40)
    a = ap.parse_args()
    sys.exit(run(a.config, a.out, a.check_links, a.max_link_checks))
