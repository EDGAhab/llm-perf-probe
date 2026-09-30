# Changed Numbers — Major Revision (2026-09-30)

Every number below is produced by a repository script. No hand-computed values.
Source of truth: `paper/revision_results_ledger.md` and the figure-number sidecars.

## Censored throttling analysis (replaces old success-only 2.3% vs 10.5%)

Script: `paper/analysis_censored_throttle.py`
Output: `/tmp/censored.log` (rerun 2026-09-30)

| Paper value | Script output line |
|---|---|
| Gemini 00:00-09:00 PDT: 86/990 bad, 8.7% [7.1, 10.6] | `P(bad|all) = 86/990=8.7% [7.1%, 10.6%]` |
| Gemini 10:00-23:00 PDT: 601/1,213 bad, 49.5% [46.7, 52.4] | `P(bad|all) = 601/1213=49.5% [46.7%, 52.4%]` |
| Gemini night P(slow|succ) 8.3% [6.7, 10.3] | `P(slow|succ) = 74/891=8.3% [6.7%, 10.3%]` |
| Gemini day P(slow|succ) 11.7% [9.5, 14.4] | `P(slow|succ) = 77/656=11.7% [9.5%, 14.4%]` |
| Gemini 429 rate 0% at 00-09, 17.5% at 10:00, 55-57% at 21-23 | hourly table lines 0-23 |

The old "2.3% vs 10.5%" success-conditional comparison is REMOVED (invalid:
mechanically produced by reject-instead-of-queue).

## 429 forensics

Script: `paper/analysis_429_forensics.py`

| Paper value | Script output |
|---|---|
| Groq: all 433 captured 429 bodies = daily token quota, limit 200,000 | `limit=200000`, `n_bodies=433` |
| Groq Used/Limit median 0.997675 | `median_used_over_limit=0.997675` |
| Gemini 429 bodies: `generate_content_free_tier_requests`, limit 500 | `quota_metric=..._free_tier_requests`, `limit=500` |
| Gemini daily 429 rates 89.4/43.1/0/53.9/0/0% (09-24 to 09-29) | per-day table |
| Mistral single 429: `backend_out_of_capacity` | body text match |
| Gemini served model `gemini-3.5-flash-lite` (alias was `gemini-flash-lite-latest`) | body field `model` |

## Tail timeseries and schema split

Script: `paper/analysis_tail_timeseries.py`
Sidecar: `paper/fig_numbers_hourly_tail.json`

| Paper value | Source |
|---|---|
| 151 slow samples; slow fraction 0.0976 [0.0505, 0.1597] | bootstrap output |
| Gemini p99 44,796.3 ms [31,662.8, 61,777.5] | bootstrap output |
| 3h-block VMR 11.89; top-3 blocks hold 43.7% | clustering output |
| Old schema 51/773 = 6.60% [5.05, 8.57] | schema split |
| New schema 100/774 = 12.92% [10.74, 15.47] | schema split |
| First fully new-schema 12h bin: 2.33% slow | bin table |
| Worst hourly: 12:00 PDT, 31.6% slow, p90 25.2 s | hourly table |
| Instrumentation change at 2026-09-27T08:13:41Z (bin 4, x=4.366) | snapshot min(ts) with dns_ms |

## Same-round comparison

Script: `paper/analysis_consistency.py`

| Paper value | Script output |
|---|---|
| Groq 0/151 peers >10 s; Mistral 0/151 peers >10 s | peer-slow counts |
| Groq 429 rate in slow rounds 43.7% vs 29.8% control, Fisher p=0.0084 | Fisher test |
| `t_first_line_ms == ttft_ms` on 100% of Gemini rows | equality check |
| True overlaps: 38.7 s and 31.2 s; 2 timestamp inversions | round-gap analysis |

## All-request success curves

Script: `paper/analysis_success_curve_bootstrap.py`
Sidecar: `paper/fig_numbers_success_curve.json`
Figure: `paper/gen_figs_rev.py` (annotations derived from sidecar, not hard-coded)

| Paper value | Sidecar |
|---|---|
| t=2 s: 0.5642 / 0.6314 / 0.9886 (Gemini/Groq/Mistral) | `t_grid_s`, `prob` |
| t=10 s: 0.6337 / 0.6364 / 0.9982 | `t_grid_s`, `prob` |

## Connection breakdown

Script: `paper/gen_figs_rev.py` (`fig_conn_breakdown`)
Sidecar values printed to stdout on each run.

| Paper value | Computation |
|---|---|
| Gemini slow: 0.7% (median-of-ratios 0.6575%) | `median_per_sample_share` |
| Groq 11.9%, Gemini 13.3%, Mistral 20.3% | `median_per_sample_share` |

The old 0.55% (ratio-of-medians) is replaced everywhere by median-of-ratios.

## Mistral accounting (corrected)

Script: `paper/analysis_consistency.py` (row counts from snapshot)

| Paper value | Source |
|---|---|
| Mistral: 2,201 total = 2,199 success (99.9%) + 1 http_429 + 1 exception | snapshot filter |
| The single exception is `RemoteDisconnected` | error field |

Old table "2200 (100.0%)" was wrong.

## Overall counts (unchanged, re-verified)

Script: snapshot row count; `paper/analysis_429_forensics.py`

- 6,604 rows; 5,149 success; 1,455 failures.
- Failures: 1,318 HTTP 429; 120 HTTP 5xx; 16 timeouts; 1 RemoteDisconnected.
- Groq 2,200 (1,403 success, 797 HTTP 429).
- Gemini 2,203 (1,547 success, 520 HTTP 429, 120 HTTP 5xx, 16 timeouts).
- Mistral 2,201 (2,199 success, 1 HTTP 429, 1 exception).

## Bootstrap CIs (medians and p99s)

Script: `paper/analysis_slow_samples.py` (block bootstrap, 3h blocks, 2000 replicates, seed 20260929)

| Paper value | Script output |
|---|---|
| Gemini median 946.0 [916.2, 997.3] | bootstrap CI |
| Groq median 1137.6 [1106.2, 1168.7] | bootstrap CI |
| Mistral median 645.8 [629.6, 664.0] | bootstrap CI |
| Groq p99 1961.3 [1686.4, 2741.1] | bootstrap CI |
| Mistral p99 2053.8 [1588.8, 3288.6] | bootstrap CI |

Gemini p99 and slow-fraction CIs are wide; slow samples are not iid (stated in Limitations).

## Reasoning overhead (Groq)

Script: `paper/analysis_slow_samples.py` (SSE event counts)

| Paper value | Script output |
|---|---|
| Median 504 SSE events with reasoning deltas before first visible token | event count |
| Median 574 ms [545.3, 590.6] reasoning-attributable | timing split |

"Chunk" = one SSE `data:` event, not a token (method correction).

## Round 2 (2026-09-30) — quota forensics reframe

Scripts: `paper/analysis_quota_forensics2.py`, `paper/analysis_blockperm.py`,
`paper/analysis_typo_checks.py`, `paper/gen_figs_quota2.py`.
Sidecar: `paper/fig_numbers_quota2.json` (figures `fig/fig_quota_daily.pdf`,
`fig/fig_quota_mixture.pdf`; all plotted numbers printed to stdout, no
hand-typed values). Source of truth: `paper/revision_results_ledger.md`
Round 2 section (R2-1 through R2-4).

### Withdrawn: 49.5% vs 8.7% day/night headline

| Paper value | Script / source | Status |
|---|---|---|
| P(bad outcome) 49.5% (day) vs 8.7% (night) | Round-1 `analysis_censored_throttle.py`: `P(bad\|all) = 601/1213=49.5%`, `86/990=8.7%` | **WITHDRAWN.** Appears only inside the two retraction sentences (abstract, intro, §4.6, conclusion) as the withdrawn claim. Never cited as evidence. |

### Gemini per-PDT-day 429 table (new)

Script: `paper/analysis_quota_forensics2.py`, section (a)

| Paper value | Script output line |
|---|---|
| 09-24: 66 n, 59 429, 89.4%, first 429 = probe cum. #1 (window from 20:50 PDT, partial) | `2026-09-24: n=66 n429=59 rate=89.39% first429_within_day_cum=1 day_first_request_is_429=True window_PDT=20:50->23:58 [PARTIAL...]` |
| 09-25: 480 n, 207 429, 43.1%, first 429 = #264 | `2026-09-25: n=480 n429=207 rate=43.12% first429_within_day_cum=264 ...=False` |
| 09-26: 480 n, 0 429, 0.0% | `n=480 n429=0 rate=0.00% first429_within_day_cum=None` |
| 09-27: 471 n, 254 429, 53.9%, first 429 = #197 | `2026-09-27: n=471 n429=254 rate=53.93% first429_within_day_cum=197 ...=False` |
| 09-28: 472 n, 0 429, 0.0% | `n=472 n429=0 rate=0.00%` |
| 09-29: 234 n, 0 429, 0.0% (through 11:47 PDT, partial) | `2026-09-29: n=234 n429=0 rate=0.00% ... [PARTIAL: snapshot ends 11:47 PDT this day]` |

Re-verified in the same run, section (b) — Groq per-PDT-day 429 rates quoted
in text: 0% (09-24), 48.5% (09-25), 25.6% (09-26), 41.2% (09-27), 35.8%
(09-28), 33.3% (09-29), from `0.0000(0/63)`, `0.4854(233/480)`,
`0.2562(123/480)`, `0.4119(194/471)`, `0.3581(169/472)`, `0.3333(78/234)`.

### Clean-day day/night slow fractions (new)

Script: `paper/analysis_quota_forensics2.py`, section (c)

| Paper value | Script output line |
|---|---|
| 09-26 night 2.51% [1.08, 5.75] (5/199) | `2026-09-26 night(00-09): slow=5/199=2.51% Wilson95=[1.08%,5.75%]` |
| 09-26 day 2.14% [0.99, 4.60] (6/280) | `2026-09-26 day(10-23): slow=6/280=2.14% Wilson95=[0.99%,4.60%]` |
| 09-28 night 14.95% [9.42, 22.92] (16/107) | `2026-09-28 night(00-09): slow=16/107=14.95% Wilson95=[9.42%,22.92%]` |
| 09-28 day 22.27% [17.53, 27.86] (55/247) | `2026-09-28 day(10-23): slow=55/247=22.27% Wilson95=[17.53%,27.86%]` |

Population: successful Gemini rows; slow = ttft > 10 s; night = 00:00-09:00
PDT, day = 10:00-23:00 PDT.

### 09-24 quota-burn arithmetic: 498/500 (new)

Script: `paper/analysis_quota_forensics2.py`, sections (e1), (e5)

| Paper value | Script output line |
|---|---|
| llm-judge-selfpref pilot: 98 Gemini requests on 09-24 (20 generations + 78 judgments), 01:24-02:02 PDT | `pilot generation models: {'gemini': 20, 'groq': 20, 'mistral': 20}`, `pilot judgment models: {'gemini': 78, 'groq': 76, 'mistral': 78}` → `CORRECTED pilot gemini requests: 20 generations + 78 judgments = 98` |
| filedrawer: 400 `gemini-flash-lite-latest` calls on 09-24 before 20:50 PDT | `filedrawer gemini rows on PDT 2026-09-24 before probe start (20:50 PDT): 400` |
| Combined 498 of the 500 daily free-tier requests | `combined = 498 vs Gemini 429-body limit = 500 generate_content_free_tier_requests/day` |

Caveat carried into the paper: logs prove concurrent Gemini traffic, not
same-key identity; the 498/500 arithmetic is corroboration, not proof.

Corroborating in-window traffic also quoted in text (same script, (e2)-(e4)):
judge full run made 100 Groq + 160 Mistral in-window requests (0 Gemini,
"key saturated per probe"); filedrawer made 300 in-window Gemini calls, all
on 09-27; specbench made 235 Gemini calls on 09-25 with 37 HTTP 429s
(`105+130=235`; `33+4=37`).

### Block permutation replaces Fisher p=0.0084 (new)

Script: `paper/analysis_blockperm.py` (2,000 perms, seed 20260930,
blocks = PDT day × 3h-bin)

| Paper value | Script output line |
|---|---|
| Slow rounds: Groq errored 66/151 = 43.7% (all http_429); control 45/151 = 29.8% | `slow rounds: groq errored 66/151 = 43.71% (of which http_429: 66)`, `control rounds: groq errored 45/151 = 29.80%` |
| Permutation one-sided p = 0.3608 | `permutation one-sided p = 0.3608` (`n_perm_with_diff>=D_obs = 721/2000`) |

The Round-1 Fisher one-sided p=0.0084 is **no longer cited as evidence**;
it appears nowhere in the Round-2 paper. The elevation is reported as
purely descriptive day-level co-clustering.

### Typo fixes (Round 2)

Script: `paper/analysis_typo_checks.py`

| Paper value | Script output line | Replaces |
|---|---|---|
| `t_first_line_ms == ttft_ms` on 151/151 slow and **1,396/1,396** non-slow | `slow: ttft==t_first_line 151/151`, `nonslow: ttft==t_first_line 1396/1396` (`n_slow=151 n_nonslow=1396 sum=1547`) | Old "1395/1395" (Round-1 ledger typo) |
| New-schema successful Gemini = **774** (old schema 773; sum 1547) | `OLD (no dns_ms) successful gemini: 773`, `NEW (dns_ms set) successful gemini: 774`, `sum = 1547` | Old "773" in text/captions |
| 12h-bin slow-rate minimum = **2.33%** (bin b5) | `minimum slow-rate bin: b5 = 2.33%` | Old "2.5%" minimum |
| Connection-phase subsample span = **58.6 h = 2.4 days** (3,462 new-schema rows) | `ts span: 58.57 hours = 2.44 days`, `new-schema rows (all providers): 3462` | Old "2.6 d" |

The schema-split slow fractions now read 6.60% [5.05, 8.57] (51/773, old)
vs 12.92% [10.74, 15.47] (100/774, new), from Round-1
`analysis_tail_timeseries.py` + the corrected 774 above.

### Table 2: 0.1 ms cells dropped

The sub-millisecond median inter-chunk gaps on Groq and Mistral (0.10 ms in
`stats_20260929.md` ITL table) are shown as `n/a`; the caption retains the
artifact-omission note. Per user preference, TeX em-dashes (`---`) were
replaced (3 occurrences: 2 table cells + caption parenthetical); en-dashes
in numeric/time ranges are unchanged.

### Title restored

Round-1 retitled the paper; Round 2 restores the registered HotCRP title
verbatim (locked by abstract registration):
"Client-Side Measurement of Free-Tier LLM Inference: Server-Side TTFT Tails
and Reasoning Overhead across Three Providers".

### Citation changes (refs.bib)

| Entry | Change |
|---|---|
| `tail-at-scale` | DOI → `10.1145/2408776.2408794`; the "DOI did not resolve" note DELETED; verified fulltext URL kept alongside |
| `artificial-analysis` | Now points at the methodology page `https://artificialanalysis.ai/methodology/performance-benchmarking`; note describes continuous measurement (standard workloads 8×/day, ~every 3 h; published metrics are the 72 h median) |
| `gemini-flashlite` | Replaced the 2.5 Flash-Lite doc with the served model's page `https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite` (model code `gemini-3.5-flash-lite`, latest update July 2026); note states the served-model string was read from HTTP 429 error bodies |
| `groq-ratelimits`, `google-ratelimits`, `mistral-ratelimits` | Kept; re-verified live 2026-09-30 |

### Numbers explicitly NOT changed in Round 2 (re-verified by re-running Round-2 scripts)

- 6,604 rows; 2,200 Groq / 2,203 Gemini / 2,201 Mistral; 1,403 / 1,547 /
  2,199 successes (63.8% / 70.2% / 99.9%).
- Gemini tail: 151/1,547 = 9.8% over 10 s; p99 44.8 s [31.7, 61.8] s; max
  82.4 s; 16 timeouts; 12h bins 2.3%-28.8%; VMR 11.89.
- Success curves: t=2 s → 0.564 / 0.631 / 0.989; t=10 s → 0.634 / 0.636 /
  0.998 (Gemini/Groq/Mistral).
- Groq reasoning: median 504 SSE events, 574 ms [545.3, 590.6] (p90 735 ms,
  mean 573 ms); Gemini/Mistral ttft_any gap 0.0 / 0.6 ms.
- Connection shares: 0.7% (Gemini slow), 11.9% / 13.3% / 20.3%
  (Groq/Gemini/Mistral); conn medians 131 / 126 / 125 ms.
- Groq TPD bodies: 433, limit 200,000, used/limit median 0.9977; Gemini
  bodies: 254, limit 500; Mistral single 429 `backend_out_of_capacity`
  (code 3505, 2026-09-27T13:48:24Z, 822.5 ms).
- 2,200 complete rounds; 38.7 s / 31.2 s overlaps; cron gaps median 180.5 s.

## Removed or replaced (no longer in the paper)

- "2.3% vs 10.5%" success-only throttling comparison (invalid).
- "No diurnal variation" / "persistent" tail claims.
- "14 days / 4,000+ samples" design target (not script-backed).
- "which we intend to do through the full 14-day window" (not script-backed).
- Success-conditional "one in ten vs one in a thousand" sentence (contradicted the all-request view).
- "episodes look provider-side" (replaced with mechanism-agnostic phrasing).
- "provider-independent constant" (softened to "similar across providers in our trace").

### Round 2 removals/replacements

- "49.5% vs 8.7%" Gemini daytime-degradation headline (withdrawn; quota
  artifact). The numbers appear only inside the retraction sentences.
- Fisher one-sided p=0.0084 for the Groq-429 elevation in Gemini-slow rounds
  (replaced by block-permutation p=0.3608; not cited as evidence anywhere).
- "1395/1395" t_first_line identity (typo; correct 1,396/1,396).
- "773" new-schema successful Gemini (typo; correct 774).
- "2.5%" as the 12h-bin slow-rate minimum (correct 2.33%, bin b5).
- "2.6 d" connection-subsample span (correct 58.6 h = 2.4 d).
- Table 2 sub-millisecond median ITL cells (em-dash → `n/a`; artifact note kept).
- Round-1 paper title ("...Tail Latency, Quota Failures, and Reasoning
  Overhead") — restored the registered HotCRP title verbatim.
- Provider-blaming "provider should disclose queueing signals" discussion
  (§4.6, built on the retracted headline) — deleted.
- "Overnight" label for 00:00-09:00 PDT (misnomer; 05:00-09:00 is inside the
  elevated slow window) — replaced with neutral clock labels.
- "This paper reports the interim frozen snapshot..." revision trace —
  deleted.
- Old `gemini-flashlite` (2.5 doc) citation — replaced with the 3.5
  Flash-Lite served-model page.
- Old Tail-at-Scale DOI note ("DOI did not resolve") — deleted; DOI updated
  to 10.1145/2408776.2408794 with the verified fulltext URL kept alongside.
- Old Artificial Analysis homepage citation — now the methodology page with
  continuous-measurement note.

## Round 3 (2026-09-30) — incident reclassification, design-flaw admission, quota-window semantics

All numbers from `paper/analysis_round3.py` (exit 0, T1 all PASS); see
`revision_results_ledger.md` Round 3 for verbatim output.

### 09-28 reclassified: "clean day (0 429s)" → provider-side incident day
- Old: 09-28 listed among "clean days" in text, figures, and legends.
- New (T1): 472 requests, 354 success, **0 429s, 107 HTTP 5xx, 11 timeouts,
  71 slow>10s**. Two sequential phases (T2a): 5xx storm 06:00–09:00 PDT
  (19/19/20/19 per hour), slow-tail event 11:00–14:00 PDT;
  Pearson(hourly 5xx, hourly slow) = −0.07 → non-overlapping phases, not
  one bad hour. The 09-28 12-h-bin comparison (14.95% vs 22.27%) is
  incident-period data, not a diurnal finding.

### Groq 36.2% refusal → design flaw
- New (T2g): mean 631.3 tokens/successful Groq request (prompt 95.0 +
  completion 536.3); 200,000/631.3 ≈ 316.8 requests/day supported vs
  480/day probe cadence → **1.52× oversubscription baked into the design**.
  The 36.2% is our own quota burn, stated as such; no longer framed as a
  finding.

### Groq 09-26 success count: 331 → 357
- Old: 331 successes mixed with PDT-day 429 rate 25.6% and n=480.
- New (T2b): 331 is the UTC-day-binned count; the PDT-day count is **357**
  (429 rate 25.62%, n=480). Text now uses PDT throughout.

### Hourly 429 ranges (rolling-window/token-bucket evidence)
- Groq (T2c): hourly 429 rate 27.50% (h12) – 48.15% (h19), **never 100%**.
- Gemini dirty hours (T2c): 87.50%–97.56%, **never 100%**; 09-25 dirty
  window (13:10–23:58 PDT) has 10 interleaved successes in 217 requests
  (4.6%). Dirty-day 429s stop 23:56–23:58, resume ~00:00–00:02 PDT.

### Co-consumer arithmetic (T2d) — 09-25 near-500 sum withdrawn
- 09-24: judge pilot 98 + filedrawer 400 = **498** vs 500 (gap 2 retained).
- 09-25: old "specbench 235 + probe 264 ≈ 499" **withdrawn** (235 was
  all-models; Gemini rows = 45, ≈42 pre-wall API calls). New: probe ≈263
  + specbench ≈42 ≈ **305** identified; gap unexplained, no sum claimed.
  specbench's own 37 429s = 33 Groq + 4 Gemini (not 37 Gemini); first
  specbench Gemini 429 at 13:32:30 PDT (after the probe's first 429).
- 09-27: timestamp-aligned 279 + 196 = **475** (naive 300+197=497
  overcounts; 21 filedrawer rows post-date the probe's first 429).
- Whether refused requests count toward quotas: **unknowable client-side**
  (stated, not assumed).

### 429 response-body coverage (T2e)
- Groq 433/797, Gemini 254/520, Mistral 1/1 rows carry a non-empty
  error_body. The `generate_content_free_tier_requests, limit: 500`
  metric is attested in Gemini 429 bodies.

### Kaplan–Meier over 16 timeouts (T2f)
- New: KM p50 = 1.1 s, p90 = 11.8 s, p95 = 24.8 s; **p99 not
  point-identifiable** (KM P(T>90s) = 1.02% > 1%; longest completed
  observation 82.7 s). Practical estimate kept: linear-interpolation p99
  44.8 s [31.7, 61.8] s; empirical p99 over 1,547 completions = 46.6 s.

### Schema slow fractions (T2h, unchanged values, qualified)
- NEW: 100/774 = **12.92%** [10.74%, 15.47%]; OLD: 51/773 = **6.60%**
  [5.05%, 8.57%] (non-overlapping CIs kept; every claim now carries the
  pre-probe-handshake confound and no trend interpretation).

### Slow-sample day distribution corrected
- Old: "slow samples cluster 09-25/27". New: of 151 slow, **09-28: 71,
  09-25: 40, 09-27: 20** (remainder elsewhere).

### Only quiet day
- 09-26 is the single fully quiet day: day/night slow fractions 2.51%
  [1.08, 5.75] vs 2.14% [0.99, 4.60] (n=1 day, descriptive).
