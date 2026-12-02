#!/usr/bin/env python3
"""Offline unit tests for ci/jobs_feed.py - fixtures only, no network."""
import json, os, sys, tempfile, unittest
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jobs_feed as jf

RSS_FIXTURE = b"""<?xml version="1.0"?><rss version="2.0"><channel>
<title>t</title>
<item><title>GRC Analyst - Gulf</title><link>https://jobs.example.com/grc1?utm_source=x</link>
<pubDate>Wed, 25 Nov 2026 10:00:00 GMT</pubDate><region>Riyadh, Saudi Arabia</region></item>
<item><title>SOC Analyst L1</title><link>https://jobs.example.com/soc1</link>
<pubDate>Wed, 25 Nov 2026 11:00:00 GMT</pubDate><region>Cairo, Egypt</region></item>
<item><title>Security Trainer</title><link>https://jobs.example.com/tr1</link>
<pubDate>Wed, 25 Nov 2026 12:00:00 GMT</pubDate><region>Dubai, UAE</region></item>
<item><title>Junior Barista</title><link>https://jobs.example.com/jb1</link>
<pubDate>Wed, 25 Nov 2026 13:00:00 GMT</pubDate><region>Remote</region></item>
<item><title>Old Pentest Role</title><link>https://jobs.example.com/pt9</link>
<pubDate>Mon, 01 Jun 2026 10:00:00 GMT</pubDate><region>Berlin, Germany</region></item>
<item><title>GRC Analyst - Gulf (dup)</title><link>https://jobs.example.com/grc1</link>
<pubDate>Wed, 25 Nov 2026 10:00:00 GMT</pubDate><region>Riyadh</region></item>
</channel></rss>"""

REMOTIVE_FIXTURE = {"jobs": [
    {"title": "Offensive Security Engineer", "company_name": "Acme",
     "url": "https://remotive.com/jobs/1", "candidate_required_location": "Worldwide",
     "publication_date": "2026-11-28T09:00:00", "category": "IT"}]}


def cfg(tmp):
    c = {"staleness_days": 30,
         "feeds": [{"name": "fixture", "format": "rss", "url": "file://fixture"}],
         "include_keywords": ["grc", "security", "pentest", "offensive", "penetration", "soc analyst"],
         "exclude_keywords": ["trainer", "instructor"],
         "rank_down_keywords": ["soc analyst"],
         "location_priorities": {
             "gulf": ["saudi", "riyadh", "uae", "dubai"],
             "germany": ["germany", "berlin"],
             "remote": ["remote", "worldwide"]}}
    p = os.path.join(tmp, "feeds.json")
    json.dump(c, open(p, "w"))
    return p


class TestParsers(unittest.TestCase):
    def test_rss(self):
        items = jf.parse_rss(RSS_FIXTURE, "fixture")
        self.assertEqual(len(items), 6)
        self.assertEqual(items[0]["title"], "GRC Analyst - Gulf")
        self.assertEqual(items[0]["location"], "Riyadh, Saudi Arabia")
        self.assertIsNotNone(items[0]["date_posted"])

    def test_remotive(self):
        items = jf.parse_remotive(REMOTIVE_FIXTURE, "remotive")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["company"], "Acme")

    def test_canon_url_strips_tracking(self):
        a = jf.canon_url("https://Jobs.Example.com/grc1/?utm_source=x&b=2")
        b = jf.canon_url("https://jobs.example.com/grc1?b=2")
        self.assertEqual(a, b)
        self.assertNotIn("utm_source", a)

    def test_parse_date_formats(self):
        self.assertIsNotNone(jf.parse_date("Wed, 25 Nov 2026 10:00:00 GMT"))
        self.assertIsNotNone(jf.parse_date("2026-11-28T09:00:00"))
        self.assertIsNotNone(jf.parse_date("2026-11-28"))
        self.assertIsNone(jf.parse_date("not a date"))
        self.assertIsNone(jf.parse_date(None))


class TestPipeline(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_fetch = jf.fetch
            jf.fetch = lambda url, timeout=30: RSS_FIXTURE
            try:
                out = os.path.join(tmp, "jobs.json")
                rc = jf.run(cfg(tmp), out, verbose=False)
            finally:
                jf.fetch = old_fetch
            self.assertEqual(rc, 0)
            d = json.load(open(out))
            # 6 fetched, 1 dup dropped, trainer+SOC excluded, barista no-match
            self.assertEqual(d["counts"]["fetched"], 6)
            self.assertEqual(d["counts"]["deduped"], 5)
            self.assertEqual(d["counts"]["dropped"]["excluded"], 1)  # trainer only
            self.assertEqual(d["counts"]["dropped"]["no_match"], 1)  # barista
            self.assertEqual(d["counts"]["kept"], 3)
            jobs = {x["title"]: x for x in d["jobs"]}
            self.assertIn("GRC Analyst - Gulf", jobs)
            self.assertIn("Old Pentest Role", jobs)
            # SOC kept (preference = rank down, not ban)
            self.assertIn("SOC Analyst L1", jobs)
            self.assertTrue(jobs["SOC Analyst L1"]["rank_down"])
            self.assertFalse(jobs["GRC Analyst - Gulf"]["rank_down"])
            self.assertEqual(jobs["GRC Analyst - Gulf"]["location_class"], "gulf")
            self.assertTrue(jobs["Old Pentest Role"]["stale"])
            self.assertFalse(jobs["GRC Analyst - Gulf"]["stale"])
            # dedup keeps tracking-stripped canonical url
            self.assertNotIn("utm_source", jobs["GRC Analyst - Gulf"]["canonical_url"])
            # shortlist: GRC (gulf) before SOC (rank_down), stale pentest excluded
            self.assertEqual(d["shortlist_urls"],
                             [jobs["GRC Analyst - Gulf"]["canonical_url"],
                              jobs["SOC Analyst L1"]["canonical_url"]])


if __name__ == "__main__":
    unittest.main()
