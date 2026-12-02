# eval/PROTOCOL.md  (v1, مسودة قبل أي تشغيل)  Draft-quality evaluation protocol, cubicle-lab only

Status: written BEFORE any run. Nothing here is transferred to the main repo. Zero spend. Any change after results are seen = new protocol version (v2) and the old results are kept, not overwritten.

## 0. What earlier lab numbers are (and are not)
The numbers reported on 7:15 to 7:41 PM (gates pass %, LangGraph 8/10 vs CrewAI 7/10) were exploratory, not evidence: the gates were used both to fix and to score, inputs were only failed drafts, n=10, no baseline, no planted controls. They are excluded from every claim below.

## 1. Questions
Q1. How good are the six rules-only gates as a detector (precision, recall, FP, FN per gate) against a gold standard?
Q2. Does adding a model rewrite step inside the pipeline improve drafts, compared blind and paired against the unrewritten draft? Hand-written improvements (reviewed-drafts file) are excluded from pipeline numbers.

## 2. Roles (nobody evaluates their own work)
- Generator: element-work (Gemini Flash-Lite) and the rewrite arms (LangGraph, CrewAI).
- Gate writer: R&D officer (L6), writes gates.py.
- Blind evaluator: (a) a separate rules scorer written independently (eval/score_rules.py, does not import gates.py), (b) a different free model than the generator, (c) human sample.
- Final judge: Mohammad. Drafts quality officer (L7) supplies the rubric and the human sample, and does not see gate results or arm names while scoring.
The evaluator is blind to origin (arm, gate result, planted or real).

## 3. Pre-registration (frozen before runs; recorded in eval/freeze.json by a workflow)
Frozen: public/radar.json hash, task text per element, generator model name and settings (temperature 0.2, max tokens), script commit hashes (gates.py, review scripts, score_rules.py), the seed, the thresholds in section 8. freeze.json is committed first; runs must read it and abort if a hash differs.

## 4. Sample
- Pool: all 30 element drafts from lab element-work, regenerated fresh (not the 17:08 UTC ones) so generation variance is measured.
- Split by seeded random stratification (seed 20261130, strata = public-facing vs internal codes): dev 10 (gates may be tuned here), test 20 (untouched until the final run). Recorded in eval/split.json.
- Regeneration: 3 independent generations of the whole pool (3 x 30 = 90 generator calls, the only large Gemini cost; spaced 6 s, backoff on 429). Variance is reported per element across the 3.
- Controls (planted, blind-mixed into the test pool, labelled only in a sealed key file eval/key.json that evaluators do not read): 10 known-defect items (invented number, repo not in radar, praise claim, wrong-question answer, typo, wrong license; at least one of each) and 5 known-good items. Built by editing real drafts, edits recorded.

## 5. Arms for Q2 (same fixed inputs, same generic prompt that does NOT contain gate rules or evaluation criteria)
0. Baseline: the draft unchanged.
A. LangGraph: one rewrite node, one verify node (checks only that the rewrite did not add unsourced numbers or names, using its own simple check, not gates.py).
B. CrewAI: single reviewer agent.
Measured per draft for every arm: model calls, tokens, wall time, failures, retries, empty or truncated outputs. Repeat: each arm run twice on the same 5 test inputs for repeatability.

## 6. Evaluation
Rubric 0 to 2 on six axes: grounding, task compliance, language, dialect, usefulness, honesty of the "عيب" line. Critical fail = fabrication or unsourced claim, wrong number, answer to a different question, violation of a stated constraint.
1. Rules scorer (independent code) gives grounding facts: every number, repo and license in the output vs input plus radar.json; length ratio; list item count vs task; the flaw line present.
2. Model evaluator (different free model, blind, randomized order, arms hidden), cap 10 calls per day, so items are batched about 5 per call. Model id is chosen at freeze time from the models the key can already call for free and recorded; if none besides Flash-Lite exists, this part is marked "same-family evaluator" as a stated limitation.
3. Human sample, shown blind: 100% of critical fails and evaluator disagreements, 20% of passes (min 5), 10% of fails (min 3), about 10 to 12 items. Agreement on critical fail: Cohen's kappa >= 0.6 required, otherwise the evaluator result is reported as unreliable.

## 7. Gate evaluation vs gold (Q1)
Gold = human label on the human sample plus the known truth of planted controls. Per gate: precision, recall, FP, FN with Wilson 95% CI. Dialect gate is declared a rough alarm only and is reported separately.

## 8. Thresholds (fixed now)
- Zero confirmed critical fails among drafts the gates pass.
- At least 90% of gate-passed drafts confirmed by the evaluators.
- Recall on planted defects >= 90%, false positives <= 15%.
- A gate below threshold stays alarm-only, never an acceptance step.
- A rewrite arm is adopted only if, in blind paired comparison against baseline, it wins significantly on grounding without losing on any other axis (bootstrap 95% interval excludes zero) and its failure rate is under 5%. Otherwise baseline stays.

## 9. Budget (Gemini free, Flash-Lite generator 15 RPM / 500 RPD, 6 s spacing)
Generation 90, rewrite arms about 2 x 20 x 2 = 80 to 100, repeats about 20, evaluator at most 10 per day. Estimated total about 200 to 220; today's use is about 270, so the work is split across today and tomorrow to stay under 500 per day. Stop if 429s persist. Cost: zero.

## 9b. Stated limitations and deviations recorded before any run
1. Evaluator model: eval/freeze.py picks a non-generator family model (gemma-*) if the key can call one. If none exists the evaluator is the same family as the generator (Flash-Lite) and every model-evaluator result carries the label "same-family evaluator". freeze.json records which case applied.
2. Dev/test contamination: while building gates v2 (7:29 PM) the R&D officer read the drafts of el10, el27, el38. el27 and el38 are in dev (no issue). el10 is in the test split, so el10 is excluded from every gate-vs-gold claim (test n = 19 for that part) and is still used for rewrite-arm comparisons. The split is not changed (seed fixed before this note).
3. "Known-good" controls are unedited drafts that must be confirmed good by the drafts officer before the control set is used; any not confirmed is dropped and the count is reported.
4. The key file for controls (eval/key.json) sits in the same public repo: it is "sealed" only by convention (no arm, scorer or evaluator reads it). Any reader of the repo can open it; this is a limit on blindness for the human reviewers only if they open it.
5. Arm A's own verify step and the independent rules scorer both check number and name provenance; their overlap is stated. The model evaluator and the human sample cover what rules cannot.
6. The independent scorer (score_rules.py) uses provenance of numbers against radar.json + the input draft + derived statistics; a computed average over only the 16 listed repos is flagged as unsupported. This over-flags el23-type statistics tasks and is reported as such.

## 10. Outputs and reporting
eval/ holds: PROTOCOL.md, elements.py, common.py, make_split.py, split.json, gen.py, make_controls.py, make_blind.py, score_rules.py, arms.py, eval_model.py, freeze.py, freeze.json, split.json, inputs.json, outputs/, scores/, human/, report.md. Report order: failures first, then n, CIs, deviations from this protocol, then what is not established. No transfer to main until Mohammad accepts the report.

## 11. v2 addendum (2026-12-01, written after v1 results were seen; v1 outputs kept unchanged)
1. Harness bug found after the v1 runs: eval_model.py batched 5 items per call with max_tokens=1500. The evaluator's JSON array was truncated on every call, giving 10/10 parse failures in eval/outputs/main_model_eval.json. That v1 file is kept as-is and is not overwritten or re-interpreted.
2. Recorded deviation: the evaluate stage ran twice on 2026-11-30 UTC (18:16 and 23:25), 10 model calls each, 20 evaluator calls in one day against the 10/day cap. The 23:25 run came from the ordered all-workflows dispatch; its output was identical to the 18:16 one, so no new commit was written. Evaluator calls stay capped at 10 per UTC day going forward.
3. Fix under v2: max_tokens 1500 to 8000; when the full-array parse fails, individually complete objects are salvaged and only unrecovered items are marked parse_failed; a failed API call is now recorded as call_failed with its status, separate from parse_failed. The cap, axes, rubric, thresholds and blindness rules are unchanged.
4. freeze.py now writes protocol_version "v2". A re-freeze runs before the next evaluate run, and the v2 evaluate runs on a new UTC day inside the cap.
