# Problem register, main repo (cubicle) and system. Opened 2026-11-30 19:5x EET. Lab: cubicle-lab.
Rule (user 7:50 PM): one version at a time. Fix the version's problems, test with evidence, add new problems found to the NEXT version's list, then move on. Nothing moves to main unless the pre-registered thresholds in eval/PROTOCOL.md support it (gates that miss thresholds go to main as alarm-only). Zero spend, free tier only.

Severity: H = wrong output or broken pipeline, M = weakens trust or measurement, L = cosmetic or housekeeping.
Status: open / fixed in lab / fixed in main / needs user decision.

| # | Problem | Evidence | Sev | Root cause | Target | Proving test | Status |
|---|---------|----------|-----|------------|--------|--------------|--------|
| P1 | main quality-gate failed 3 runs | runs 46469126882 (17:04 UTC) and two earlier, step "Check public/ files" | H | index.html size budget 20000 B, page grew to 25554 B | v6.27 | quality-gate green on main | fixed in main (budget 40000), runs 46471428422 and 46471609873 green. Residual: the budget is a number picked by hand, no measure of what is a sane size (see P9) |
| P2 | lab layer-cycle failed at commit | run 46462728155 | H | git pull --rebase conflict on push with concurrent bot commits | v6.27 | lab layer-cycle run green | fixed in lab, run 46470727459 green. NOT in main (layer-cycle stays disabled in main by user order) |
| P3 | lab Pages deploy failed | run 46462763066 at configure-pages | M | Pages source not set (API 404) | v6.27 | lab pages.yml green and site HTTP 200 | fixed in lab, run 46471063120 |
| P4 | Footer shows v6.21 (reported by accounts agent) | not reproduced: github.io page shows v6.25 and v6.26 text | M | unknown, may be a different page or cached copy | v6.27 | ask user which page; then grep the live page for the version string | open, needs user answer on which page |
| P5 | Header version out of step with Doc | live header v6.25, Doc has v6.26 sections | L | version string updated by hand in two places | v6.28 | one source of truth for the version, checked by quality-gate | open |
| P6 | Drafts repeat the same repo and number | gates v2: harry0703/MoneyPrinterTurbo and 146773 in 11 to 12 of 30 drafts (lab gates.json run 46475813274) | H | prompt gives all elements the same top-4-per-team context, model picks the first repo | v6.28 | repetition count per entity under cap 4 across a fresh 30-draft run, measured by the independent scorer | open |
| P7 | Gate weaknesses (false positive and false negative) | list numbering, identifiers, task numbers flagged; claim words and wrong item count missed; el23 mean over 16 listed repos flagged | M | gates written by the same agent that tuned them, no gold set | v6.28 | gate precision, recall, Wilson CI against gold per eval/PROTOCOL.md section 7 | open, v2 exploratory |
| P8 | Earlier comparison numbers not evidence | LangGraph 8/10 vs CrewAI 7/10: same gates for fixing and scoring, failed inputs only, n=10 | H | design bias | v6.27 | replaced by eval protocol runs | superseded, numbers excluded |
| P9 | Health counter "51 working" is a layer counter | lab health.json | M | counts layer cycles, not real work | v6.29 | site status computed from element drafts (done for element count) plus health.json recomputed | open |
| P10 | Review tab data is hand-made | public/work-reviewed/index.json is the quality officer's file, not pipeline output | M | no automatic review step in the pipeline | v6.29 | pipeline-made reviewed drafts compared blind with baseline (eval Q2) | open, depends on Q2 result |
| P11 | Gemini daily quota | about 270 of 500 used before the eval | M | 30 element calls daily plus experiments | v6.27 | usage.json shows total per day under 450 for a full eval day | open, eval split over 2 days |
| P12 | Dormant gates files landed in main before the stop | main commits "gates v2", "gates workflow", "gates: results" (17:41 to 17:42 UTC) | L | upload and dispatch were one minute before user order | v6.27 | user decision on deletion or keep as alarm-only | needs user decision |
| P13 | 90-day same-employer rule not changed | Doc v6.25 changelog | L | no user evidence found for the "same role only" tweak | v6.27 | user states exact wording, then Doc amended and logged | needs user decision |
| P14 | Evaluation blindness limits | key.json would sit in a public repo | M | single public repo | v6.27 | key kept out of the repo, only its sha256 committed | handled: key held outside the repo |
| P15 | Cloudflare site (presidential-office-git.pages.dev) not verified | could not read it from the browser tools used | L | not checked by me | v6.27 | fetch and compare version string with github.io | open |
| P16 | Upload path is fragile | first upload after a fresh browser lease silently did not commit (exp/review_compare.py, 7:27 PM) | M | UI upload relied on timing | v6.28 | every upload followed by a commits API check | open, workaround in use |

## Version plan
- v6.27 (now): evidence base. Freeze and run the eval protocol day 1, close P1 to P4, P11 to P15 (decisions from user where marked), replace P8.
- v6.28: fix P6 (repetition) and P7 (gates tuned only on dev, judged on test), P5, P16.
- v6.29: P9, P10 (only if the rewrite arm passes the pre-registered adoption rule).
Each version ends with a test report and its new problems copied into the next version's list below.

## New problems appended after each version test
(empty until the first version test finishes)
