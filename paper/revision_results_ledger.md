# Major Revision — analysis results ledger
All numbers below are quoted verbatim from child-agent script output. Scripts saved in this dir.

## Child 6/6 — A6+A7 tail time series + hourly (script: analysis_tail_timeseries.py, fig: fig_numbers_hourly_tail.json)
- Gemini: 2203 rows total, 1547 successful, 656 failed. Sanity: 0 rows error-null/ttft-null, 0 rows error-set/ttft-set.
- Schema split (successful gemini): OLD (no dns_ms) n=773, NEW n=774, +1 transition row counted in OLD.
- 12h bins (UTC-anchored 2026-09-25 03:50), slow=ttft>10s, Wilson 95% CI:
  b0: 20/184=10.87% [7.15,16.19]; b1: 19/84=22.62% [14.99,32.65]; b2: 6/178=3.37% [1.55,7.16];
  b3: 6/241=2.49% [1.15,5.32]; b4: 19/231=8.23% [5.33,12.49]; b5: 1/43=2.33% [0.41,12.06];
  b6: 15/109=13.76% [8.52,21.47]; b7: 53/184=28.80% [22.75,35.73]; b8: 9/233=3.86% [2.05,7.18];
  b9: 3/60=5.00% [1.71,13.70].
- Schema split: OLD 51/773=6.60% [5.05,8.57] median 908.7ms (span 09-25T03:52→09-27T08:10 UTC);
  NEW 100/774=12.92% [10.74,15.47] median 998.5ms (span 09-27T08:13→09-29T18:47 UTC). CIs do not overlap.
- Hourly PDT (successful gemini), worst by slow fraction: h12 n=57 med=1102.7 p90=25232.7 slow=31.58% [21.00,44.48];
  h14 n=36 med=1002.8 p90=16377.2 slow=27.78% [15.85,43.99]; h13 n=38 med=4157.5 p90=19397.7 slow=26.32% [14.97,42.01];
  h11 n=72 med=1165.2 p90=31286.9 slow=23.61% [15.30,34.60]; h6 n=80 med=1004.3 p90=24899.2 slow=21.25% [13.71,31.42].
- Elevated window: hours 5-14 PDT (>=9.88% slow). Zero-slow hours: 1 (n=98), 16 (n=43), 18 (n=42), 21 (n=45). Hours 15-4 otherwise <=5.15%.
- Interpretation: episodic/diurnal, not monotonic worsening; no clean step at instrumentation (lands mid-bin-4; bin5 first fully-NEW=2.33%); diagnostic is separate pre-probe handshake, cannot change reuse; body barely moved (908.7 vs 998.5ms) while tail split -> provider-side episodes.

## PARENT DECISION — Data Availability (2026-09-29, supersedes placeholder instruction)
Policy: RELEASE NOW (public, immediately) — NOT upon acceptance, NOT upon-request.
- Data Availability section must state: measurement code, the frozen snapshot (data/snapshot_20260929.jsonl, 6,604 rows), and all analysis scripts are publicly released.
- Use placeholder links [REPO_URL] and [ZENODO_DOI] in the text. Parent does the actual GitHub+Zenodo release after revision completes, then fills real URLs; expect ONE final recompile pass for that.
- Section must also state: release excludes credentials (auth uses dynamic surrogates; no secrets in the repo); the live probe log (data/probe.jsonl, still growing) is NOT part of the frozen artifact.
- No [AUTHOR DECISION NEEDED] placeholder anymore. AI disclosure stays option (c), finalized.

## Child 1/6 — A3 censored throttling redo (script: analysis_censored_throttle.py)
- Data-quality: gemini error-null/ttft-null rows = 0; error=='timeout' rows = 16 (exact string "timeout"); distinct gemini errors: None, http_429, http_5xx, timeout. groq rows 2200, gemini 2203.
- GEMINI NIGHT (00-09 PDT): n_all=990, n_success=891.
  P(bad|all)=86/990=8.7% [7.1,10.6]; P(slow|success)=74/891=8.3% [6.7,10.3]; P(rejected|all)=12/990=1.2% [0.7,2.1].
- GEMINI DAY (10-23 PDT): n_all=1213, n_success=656.
  P(bad|all)=601/1213=49.5% [46.7,52.4]; P(slow|success)=77/656=11.7% [9.5,14.4]; P(rejected|all)=524/1213=43.2% [40.4,46.0].
- Hourly gemini 429 rate (PDT): h0-9 = 0.0% all; h10 17.5% (17/97); h11 18.8% (18/96); h12 23.8% (19/80); h13 44.3% (35/79); h14 46.8% (37/79); h15 46.8% (37/79); h16 45.6% (36/79); h17 45.7% (37/81); h18 46.8% (37/79); h19 49.4% (40/81); h20 47.7% (41/86); h21 55.0% (55/100); h22 55.6% (55/99); h23 57.1% (56/98).
- Hours with rate>50%: {21,22,23}. Hours with 0%: 0-9.
- Old comparison recomputed (throttled = rate>50%): inside 3/131=2.3% [0.8,6.5]; outside 148/1416=10.5% [9.0,12.2]. Matches parent expectation exactly (131+1416=1547).
- GROQ contrast NIGHT: n_all=990; P(bad|all)=381/990=38.5% [35.5,41.6]; P(slow|success)=2/611=0.3% [0.1,1.2]; P(rejected|all)=379/990=38.3% [35.3,41.4].
- GROQ contrast DAY: n_all=1210; P(bad|all)=419/1210=34.6% [32.0,37.3]; P(slow|success)=1/792=0.1% [0.0,0.7]; P(rejected|all)=418/1210=34.5% [31.9,37.3].
- WORDING NOTE for writer: the hourly table shows a GRADIENT (0% at 0-9, 17.5-49.4% at 10-20, 55-57% at 21-23). The old draft's "21-23" (intro) vs "10-23" (§4.5) were different thresholds of the same gradient. Unify by describing the full shape; avoid reusing the ambiguous "throttled hours" label. The censored DAY-vs-NIGHT comparison (reviewer's suggestion) is the primary analysis.
- Discussion: censored P(bad|all) reverses the old pattern (day far worse overall); under reject-instead-of-queue the old 2.3-vs-10.5 gap is mechanical; groq's ~35-38% rejection with ~0% slowness is the reject-instead-of-queue signature; but censored analysis cannot observe the counterfactual latency of rejected requests — establish "daytime service unambiguously worse overall", not causation.

## Child 4/6 — A8 success curves + A9 block bootstrap (script: analysis_success_curve_bootstrap.py, fig: fig_numbers_success_curve.json)
- Success-definition check: 6604 rows, 5149 success, 1455 failed; 0 rows where (error null)!=(ttft not null). Failure breakdown: 1318 http_429, 120 http_5xx, 16 timeout, 1 exception:RemoteDisconnected.
- Success curve P(first token within t s) over ALL rows:
  t:      0.5    1      1.5    2      2.5    3      4      5      7.5    10     15     20     30     60
  gemini: 0.0000 0.4008 0.5452 0.5642 0.5724 0.5810 0.5951 0.5996 0.6196 0.6337 0.6514 0.6659 0.6818 0.6995
  groq:   0.0000 0.1532 0.6050 0.6314 0.6327 0.6350 0.6350 0.6359 0.6364 0.6364 0.6373 0.6373 0.6377 0.6377
  mistral:0.0854 0.9405 0.9800 0.9886 0.9905 0.9927 0.9950 0.9968 0.9982 0.9982 0.9991 0.9991 0.9991 0.9991
  (n_all: gemini 2203/ok 1547; groq 2200/ok 1403; mistral 2201/ok 2199)
- Key: gemini P<=2s=0.5642, P<=3s=0.5810, P<=10s=0.6337; groq 0.6314/0.6350/0.6364; mistral 0.9886/0.9927/0.9982.
- Gemini honest-SLO (successful, n=1547): share ttft>2000ms = 0.1965 (~20%); share ttft>3000ms = 0.1726.
- Block bootstrap (seed 20260929, 2000 reps, 37 3h-blocks over 110.96h), 95% CIs:
  gemini median 946.0 [916.2,997.3]; groq median 1137.6 [1106.2,1168.7]; mistral median 645.8 [629.6,664.0];
  gemini p99 44796.3 [31662.8,61777.5]; groq p99 1961.3 [1686.4,2741.1]; mistral p99 2053.8 [1588.8,3288.6];
  gemini slow fraction 0.0976 [0.0505,0.1597]; groq reasoning-gap median 574.2 [545.3,590.6].
- Clustering: gemini slow n=151 across 37 blocks; per-block mean 4.0811 var 48.5210 VMR=11.8893; top-3 blocks (32,18,16) hold 43.71% of slow samples -> strongly clustered, bursty incident-like.
- Note: wide p99 CI [31.7s,61.8s] and slow-fraction CI [5.1%,16.0%] are honest evidence the snapshot has too few slow incidents to pin the tail -> belongs in Limitations.

## Child 2/6 — A1+A2 429 forensics (script: analysis_429_forensics.py, fig: fig_numbers_429.json)
- Expectation check: groq bodies with content = 433 (exact as expected); gemini bodies = 254 (exact).
- Per-provider totals: groq rows=2200 success=1403 http_429=797 timeout=0 http_5xx=0;
  gemini rows=2203 success=1547 http_429=520 timeout=16 http_5xx=120;
  mistral rows=2201 success=2199 http_429=1 timeout=0 http_5xx=0 exception=1.
  (Failure grand total 1455 = 1318 429 + 120 5xx + 16 timeout + 1 exception.)
- GROQ 429s: all 433 bodies = "tokens per day (TPD)"; limit always 200000; Used/Limit median=0.997675 p10=0.996411 p90=0.998843 (Used median=199535, range 198886-199997); median Requested tokens=649.0.
  Attribution: OUR OWN daily token quota exhaustion (client-side). Groq headers on 429s: x-ratelimit-remaining-requests ~1000, x-ratelimit-remaining-tokens ~8000 -> per-minute/request limits NOT binding; only the 200k/day token quota binds.
- Groq daily burn (successful rows, UTC date): 09-25: 151058 tok / 246 req; 09-26: 175430 / 331; 09-27: 191459 / 280; 09-28: 206084 / 302; 09-29: 161702 / 244. Hypothesis SUPPORTED: our burn sits at/just under the 200k cap; Groq's own Used counter (198886-199997) matches our cumulative consumption. ~250-330 req/day x ~649-token median requested completions (long gpt-oss reasoning traces) exhausts the quota. Caveat: burn counts successful rows only; true consumption higher.
- Groq hourly 429 rate PDT (429s/n): 00:0.2857(28/98) 01:0.3878(38/98) 02:0.3232(32/99) 03:0.4062(39/96) 04:0.4600(46/100) 05:0.4592(45/98) 06:0.4653(47/101) 07:0.3500(35/100) 08:0.3000(30/100) 09:0.3900(39/100) 10:0.4082(40/98) 11:0.3474(33/95) 12:0.2750(22/80) 13:0.2911(23/79) 14:0.3291(26/79) 15:0.2911(23/79) 16:0.2785(22/79) 17:0.3333(27/81) 18:0.4684(37/79) 19:0.4815(39/81) 20:0.4578(38/83) 21:0.3000(30/100) 22:0.3030(30/99) 23:0.2857(28/98). Spread around the clock (28-48%).
- Groq per-PDT-day 429 rate: 09-24: 0.0000(0/63); 09-25: 0.4854(233/480); 09-26: 0.2562(123/480); 09-27: 0.4119(194/471); 09-28: 0.3581(169/472); 09-29: 0.3333(78/234).
- Sawtooth: NO lock. After exhaustion hours (e.g. 09-25 04-06 at 0.80/1.00/1.00/0.95) the rate falls (0.50/0.25/0.30) then spikes again 18-20 (0.80/0.95/0.85). Oscillates 0.15-1.0, never sustained 1.0. (Caveat: quota presumably resets on Groq's own boundary, likely UTC midnight; PDT binning blurs edges.)
- GEMINI 429s: 520 total, 254 bodies; ALL bodies name metric=generativelanguage.googleapis.com/generate_content_free_tier_requests, limit=500. All 254 bodies name the concrete model "gemini-3.5-flash-lite" (requested alias was gemini-flash-lite-latest; successful rows' model field = gemini-flash-lite-latest x1547).
  Gemini 429 headers: 0/520 rows have non-null headers (no retry-after data); body "Please retry in Xs" values 1.2-60.0s (jittered per-request, not a fixed tier reset).
- Gemini hourly 429 rate PDT: h0-9 all 0.0000; h10 0.1753(17/97); h11 0.1875(18/96); h12 0.2375(19/80); h13 0.4430(35/79); h14 0.4684(37/79); h15 0.4684(37/79); h16 0.4557(36/79); h17 0.4568(37/81); h18 0.4684(37/79); h19 0.4938(40/81); h20 0.4767(41/86); h21 0.5500(55/100); h22 0.5556(55/99); h23 0.5714(56/98).
- Gemini per-PDT-day 429 rate: 09-24: 0.8939(59/66); 09-25: 0.4313(207/480); 09-26: 0.0000(0/480); 09-27: 0.5393(254/471); 09-28: 0.0000(0/472); 09-29: 0.0000(0/234).
  KEY NUANCE: Gemini's 429 pattern is EPISODIC BY DAY, not a daily window — three of six days (09-26, 09-28, 09-29) had ZERO 429s. The "10:00-23:00 quota window" description must be qualified: it held only on 09-24/25/27.
- MISTRAL single 429: ts 2026-09-27T13:48:24Z, http 429, total_ms=822.5, headers null; body: {"object":"error","message":"Not enough capacity available for this request, please retry later.","type":"backend_out_of_capacity","param":null,"code":"3505","raw_status_code":429} -> genuine provider-side capacity shortage (contrast case).
- Caveats: 364/797 groq + 266/520 gemini 429s predate new schema (no bodies/headers); body findings cover 2026-09-27 onward only; rates use all rows.

## Child 5/6 — A11 consistency + A12 citations (script: analysis_consistency.py)
- Basics: TOTAL_ROWS=6604, NEW_SCHEMA_ROWS=3462. Success-definition edge cases all 0. Error counts: http_429=1318, success=5149, timeout=16, http_5xx=120, exception:RemoteDisconnected=1.
- Per-provider (mistral 2200-vs-2199 SETTLED): groq total=2200 success=1403 (63.8%) 429=797 (36.2%);
  gemini total=2203 success=1547 (70.2%) 429=520 (23.6%) timeout=16 (0.7%) 5xx=120 (5.4%);
  mistral total=2201 success=2199 (99.9%) 429=1 other=1 (exception:RemoteDisconnected).
  FIX: old table listed mistral 2200 (100.0%) — the RemoteDisconnected row was silently folded into success. Rewrite: mistral success = 2199 (99.9%) + one "other" row. (Lines 129/360 "refused a single request in 2,201" are fine.)
- Medians cross-check (all-success): groq n=1403 med=1137.6; gemini n=1547 med=946.0; mistral n=2199 med=645.8 ms.
- Connection share, gemini new-schema slow (n=100): median-of-ratios=0.6575% -> 0.7% (TEXT's number); ratio-of-medians=0.5517% -> 0.55% (FIGURE's number). RESOLVED.
- 11.9%/20.3% derivation (population: new-schema success rows): groq n=722 median-of-ratios=11.9272% -> 11.9%; gemini n=774 median-of-ratios=13.2620% -> 13.3%; mistral n=1152 median-of-ratios=20.3210% -> 20.3%. ALL are median-of-ratios; but paper.tex line 324 says "X% of median TTFT" (= ratio-of-medians wording) -> WORDING WRONG, numbers right.
- RECOMMENDATION: use median-of-ratios everywhere. Keep numbers 0.7% / 11.9% / 13.3% / 20.3%; fix line-324 wording to "median per-sample share of TTFT"; recompute figure's 0.55% -> 0.7%. Note: 3 rows (1/provider) have null TLS component, excluded; conn medians 131/126/125 ms.
- Verbatim quotes captured for writer: intro lines 109-112 ("429-heavy hours are 21:00--23:00 ... decoupled"); lines 126-129 ("clustered 10:00--23:00", "refused a single request in 2,201", "5.4% HTTP 5xx"); lines 356-366 (hourly 429 wording: Groq 28-48% every hour; Gemini 0% overnight, 18% at 10:00 -> 55-57% at 21:00-23:00); fig caption lines 385-387; throttling section lines 401-406 (3/131=2.3% vs 148/1416=10.5%).
- CITATIONS: LLMPerf https://github.com/ray-project/llmperf -> OK (repo exists, archived, Apache-2.0, "A Tool for evaulation the performance of LLM APIs"). Artificial Analysis https://artificialanalysis.ai -> OK (independent AI benchmarking site, latency/TTFT comparisons). Dean & Barroso DOI https://doi.org/10.1145/2409776.2409812 -> direct open FAILED (HTTP 404); existence confirmed via web search but DOI mapping UNVERIFIED -> writer must verify via ACM DL or DROP.

## A12 citation resolution (coordinator-verified, 2026-09-30)
- Dean & Barroso "The Tail at Scale": doi.org direct open FAILED (HTTP 404); ACM DL direct open blocked (HTTP 403, bot rejection) — neither proves invalidity. BUT the paper itself was directly fetched and verified at https://cacm.acm.org/magazines/2013/2/160173-the-tail-at-scale/fulltext (content matches: key insights, hedged/tied requests, fan-out analysis). University course pages (CMU 14-740, UCSD CSE 124, Cornell) corroborate "Dean and Barroso, CACM 2013, pp. 74-80".
  WRITER RULE: cite with the verified fulltext URL above + full bibliographic detail (Dean, J. and Barroso, L.A., Commun. ACM 56(2), Feb. 2013, pp. 74-80). Do NOT print the bare DOI 10.1145/2409776.2409812 as a resolvable identifier since doi.org did not resolve for us; if the DOI string is included it must be alongside the verified URL. A plain bib entry without the verified URL is not acceptable.
- LLMPerf: https://github.com/ray-project/llmperf VERIFIED (repo exists, public, archived, Apache-2.0, "A Tool for evaulation the performance of LLM APIs"). Note archived status in the citation context.
- Artificial Analysis: https://artificialanalysis.ai VERIFIED (independent AI benchmarking site with TTFT/latency comparisons).

## Child 3/6 — A4+A5+A10 slow-sample pairing, first-byte, overlap (script: analysis_slow_samples.py, output: analysis_slow_samples_output.txt)
- Round reconstruction: list(PROVIDERS)=['groq','gemini','mistral']; n_complete_rounds=2200; 4 preamble rows excluded (row0 gemini 429 2026-09-25T03:50:28Z; row1 gemini 429 03:50:53Z; row2 mistral ttft 979.5ms 03:50:54Z; row3 gemini ttft 923.2ms 03:52:09Z); 0 trailing partial; 0/2200 triples violate within-triple ts ordering.
- Within-round ts spread: median=11.3s p90=18.2 p99=71.9 max=102.3s. Peer offsets: gemini_minus_groq median=5.4s (max 9.9); mistral_minus_gemini median=26.9s (max 88.2).
- A4 same-round pairing: n_gemini_slow=151 (ttft>10s; median=21773.5 p90=44869.3 max=82439.9ms).
  Slow-round groq: n=151, errored=66 (frac 0.4371, ALL http_429), with ttft=85, median_ttft=1138.9ms, n_ttft>10s=0.
  Slow-round mistral: n=151, errored=1 (frac 0.0066), with ttft=150, median_ttft=714.9ms, n_ttft>10s=0.
  Control (151 hour-matched rounds, seed=20260929; control gemini median ttft=942.4 max=9684.2): groq errored=45 (frac 0.2980), median_ttft=1135.8, 0 >10s; mistral errored=0, median_ttft=647.3, 0 >10s.
  Fisher exact one-sided p=0.0084 (groq error elevation slow vs control). Sensitivity excluding 4 overlap-involved triples: n_slow 148, groq frac_errored=0.4257, medians unchanged.
  ANSWER: when gemini is slow, same-round groq/mistral are NOT slow (zero peers >10s; peer medians match control). Only co-occurrence: groq 429 ERROR-rate elevation (43.7% vs 29.8%) — error-rate elevation, NOT latency contagion. CAUTION for writer: control matched on PDT hour only, not day; residual day-level confounding possible; do not overclaim mechanism.
- A5 first-byte proxy: gemini slow t_first_line median=21773.5ms (identical to ttft); non-slow median=917.7 p90=2313.2 max=9928.7ms. ttft_ms MINUS t_first_line_ms: median=0.0 p90=0.0 max=0.0 for BOTH slow and non-slow; fraction ttft==t_first_line = 1.0000 (151/151 slow, 1395/1395 non-slow). gemini ttft_any == ttft (no reasoning-token gap). Context: groq t_first_line median=564.5 (n=1403); mistral 632.7 (n=2198).
  Handshake diagnostics slow vs non-slow medians: dns 0.4 vs 0.3; tcp 56.0 vs 55.9; tls 69.5 vs 69.5 (identical).
  ANSWER: on slow samples the first byte is late by the FULL amount (delay accumulates before first byte); independent handshake diagnostics identical. So delay is past the client handshake, in time-to-first-byte — but writer must NOT claim "server-side proven": cannot exclude request upload, TCP RTO, Google edge/frontend queueing. Phrase as "downstream of the client-observed handshake" with explicit limits.
- A10 overlap: per-round duration proxy (mistral.ts-groq.ts): median=11.3s p90=18.2 max=102.3; n_rounds>180s=0. Round-start gaps (groq.ts[k+1]-groq.ts[k]): median=180.5 p5=118.8 p95=242.6 min=-3.3 max=419.9s (cron irregular). n_true_start_time_overlaps=2: triples #1704->#1705 overlap 38.734s; #1707->#1708 overlap 31.166s (both 2026-09-28). n_ts_inversions_in_file_order=2, both at round boundaries (rows 5118->5119, 5127->5128). Limitation: duration proxy understates true round length (excludes mistral's own probe time).

## Round 2 (2026-09-30) - quota reframe (scripts: analysis_quota_forensics2.py, analysis_blockperm.py, analysis_typo_checks.py, gen_figs_quota2.py; fig sidecar: fig_numbers_quota2.json)
All numbers below are quoted verbatim from child-agent (analysis subagent) script output. Scripts saved in this dir. Frozen snapshot untouched (6,604 rows, read-only). Time convention: PDT = America/Los_Angeles (UTC-7 in Sep 2026) unless noted.

### R2-1 quota forensics (script: analysis_quota_forensics2.py)
Expectation-vs-actual summary: ALL SIX Gemini per-PDT-day rows MATCH parent-verified expectations; both Groq tables match round-1 ledger; clean-day day-vs-night slow fractions match expectations.
DISCREPANCIES found (2):
  D1 (pilot model mix): parent expected llm-judge-selfpref pilot = 60 gemini generations + 232 gemini judgments = 292 gemini requests. Actual model mix in data/generations.jsonl = {gemini:20, groq:20, mistral:20} and data/judgments.jsonl = {gemini:78, groq:76, mistral:78} -> 20+78 = 98 gemini requests (PDT 2026-09-24 01:24-02:02, before probe window; evidence of same-day shared-credential burn, but 98 not 292).
  D2 (script-internal only): my expectation tuple for 09-24 used first429_within_day_cum=None, but the day's first request WAS a 429 so the correct value is 1; fixed in-script, final numbers MATCH.
Verbatim output:

    == SANITY ==
    total_rows: 6604
    time convention: PDT = America/Los_Angeles (UTC-7 in Sep 2026)

    == (a) GEMINI per-PDT-day 429 table ==
    2026-09-24: n=66 n429=59 rate=89.39% first429_within_day_cum=1 day_first_request_is_429=True window_PDT=20:50->23:58 [PARTIAL: probe started 20:50 PDT this day]
    2026-09-25: n=480 n429=207 rate=43.12% first429_within_day_cum=264 day_first_request_is_429=False window_PDT=00:01->23:58
    2026-09-26: n=480 n429=0 rate=0.00% first429_within_day_cum=None day_first_request_is_429=False window_PDT=00:02->23:58
    2026-09-27: n=471 n429=254 rate=53.93% first429_within_day_cum=197 day_first_request_is_429=False window_PDT=00:02->23:56
    2026-09-28: n=472 n429=0 rate=0.00% first429_within_day_cum=None day_first_request_is_429=False window_PDT=00:00->23:59
    2026-09-29: n=234 n429=0 rate=0.00% first429_within_day_cum=None day_first_request_is_429=False window_PDT=00:03->11:47 [PARTIAL: snapshot ends 11:47 PDT this day]
    -- expectation check (expected vs actual) --
    2026-09-24: expected (66, 59, True, 1) vs actual (66,59,True,1) -> MATCH
    2026-09-25: expected (480, 207, False, 264) vs actual (480,207,False,264) -> MATCH
    2026-09-26: expected (480, 0, False, None) vs actual (480,0,False,None) -> MATCH
    2026-09-27: expected (471, 254, False, 197) vs actual (471,254,False,197) -> MATCH
    2026-09-28: expected (472, 0, False, None) vs actual (472,0,False,None) -> MATCH
    2026-09-29: expected (234, 0, False, None) vs actual (234,0,False,None) -> MATCH

    == (b) GROQ per-PDT-day 429 table ==
    2026-09-24: n=63 n429=0 rate=0.00% first429_within_day_cum=None day_first_request_is_429=False [PARTIAL: probe started 20:50 PDT]
    2026-09-25: n=480 n429=233 rate=48.54% first429_within_day_cum=10 day_first_request_is_429=False
    2026-09-26: n=480 n429=123 rate=25.62% first429_within_day_cum=2 day_first_request_is_429=False
    2026-09-27: n=471 n429=194 rate=41.19% first429_within_day_cum=4 day_first_request_is_429=False
    2026-09-28: n=472 n429=169 rate=35.81% first429_within_day_cum=1 day_first_request_is_429=True
    2026-09-29: n=234 n429=78 rate=33.33% first429_within_day_cum=4 day_first_request_is_429=False [PARTIAL: snapshot ends 11:47 PDT]

    == (c) clean-day day-vs-night slow fraction ==
    population: successful gemini rows (error null and ttft not null); slow = ttft_ms > 10000; night = 00:00-09:00 PDT, day = 10:00-23:00 PDT
    2026-09-26 night(00-09): slow=5/199=2.51% Wilson95=[1.08%,5.75%]
    2026-09-26 day(10-23): slow=6/280=2.14% Wilson95=[0.99%,4.60%]
    2026-09-28 night(00-09): slow=16/107=14.95% Wilson95=[9.42%,22.92%]
    2026-09-28 day(10-23): slow=55/247=22.27% Wilson95=[17.53%,27.86%]
    parent expectation: 9/26 night 2.5% vs day 2.1%; 9/28 night 15.0% vs day 22.3% (no consistent day-night pattern)

    == (d) mixture-artefact demo: hourly 429 rate (Gemini) ==
    hour | pooled(n/429/rate) | dirty-days | clean-days
    h00: pooled 0/98=0.00% | dirty 0/39=0.00% | clean 0/59=0.00%
    h01: pooled 0/98=0.00% | dirty 0/39=0.00% | clean 0/59=0.00%
    h02: pooled 0/99=0.00% | dirty 0/40=0.00% | clean 0/59=0.00%
    h03: pooled 0/95=0.00% | dirty 0/37=0.00% | clean 0/58=0.00%
    h04: pooled 0/101=0.00% | dirty 0/41=0.00% | clean 0/60=0.00%
    h05: pooled 0/98=0.00% | dirty 0/38=0.00% | clean 0/60=0.00%
    h06: pooled 0/101=0.00% | dirty 0/41=0.00% | clean 0/60=0.00%
    h07: pooled 0/100=0.00% | dirty 0/40=0.00% | clean 0/60=0.00%
    h08: pooled 0/100=0.00% | dirty 0/40=0.00% | clean 0/60=0.00%
    h09: pooled 0/100=0.00% | dirty 0/40=0.00% | clean 0/60=0.00%
    h10: pooled 17/97=17.53% | dirty 17/39=43.59% | clean 0/58=0.00%
    h11: pooled 18/96=18.75% | dirty 18/39=46.15% | clean 0/57=0.00%
    h12: pooled 19/80=23.75% | dirty 19/41=46.34% | clean 0/39=0.00%
    h13: pooled 35/79=44.30% | dirty 35/40=87.50% | clean 0/39=0.00%
    h14: pooled 37/79=46.84% | dirty 37/39=94.87% | clean 0/40=0.00%
    h15: pooled 37/79=46.84% | dirty 37/41=90.24% | clean 0/38=0.00%
    h16: pooled 36/79=45.57% | dirty 36/39=92.31% | clean 0/40=0.00%
    h17: pooled 37/81=45.68% | dirty 37/41=90.24% | clean 0/40=0.00%
    h18: pooled 37/79=46.84% | dirty 37/39=94.87% | clean 0/40=0.00%
    h19: pooled 40/81=49.38% | dirty 40/41=97.56% | clean 0/40=0.00%
    h20: pooled 41/86=47.67% | dirty 41/46=89.13% | clean 0/40=0.00%
    h21: pooled 55/100=55.00% | dirty 55/60=91.67% | clean 0/40=0.00%
    h22: pooled 55/99=55.56% | dirty 55/59=93.22% | clean 0/40=0.00%
    h23: pooled 56/98=57.14% | dirty 56/58=96.55% | clean 0/40=0.00%
    -- pooled gradient endpoints (h0-9 vs h21-23), for wording only --
    h0: 0/98 = 0.00%
    h9: 0/100 = 0.00%
    h10: 17/97 = 17.53%
    h21: 55/100 = 55.00%
    h22: 55/99 = 55.56%
    h23: 56/98 = 57.14%

    == (e1) llm-judge-selfpref pilot 9/24 (data/) ==
    pilot generations: n=60, ts range: 2026-09-24T08:24:11+0000 .. 2026-09-24T08:30:53+0000
    pilot judgments:   n=232, ts range: 2026-09-24T08:30:55+0000 .. 2026-09-24T09:02:05+0000
    pilot generations PDT range: 2026-09-24 01:24:11-07:00 .. 2026-09-24 01:30:53-07:00
    pilot judgments  PDT range: 2026-09-24 01:30:55-07:00 .. 2026-09-24 02:02:05-07:00
    pilot generation models: {'gemini': 20, 'groq': 20, 'mistral': 20}
    pilot judgment models:   {'gemini': 78, 'groq': 76, 'mistral': 78}
    parent expectation was '60 gemini generations + 232 gemini judgments = 292'; actual model mix below
    CORRECTED pilot gemini requests: 20 generations + 78 judgments = 98 (all on PDT 2026-09-24, BEFORE probe window; evidence of shared-credential burn on the 9/24 quota day)

    == (e2) llm-judge-selfpref full run (data_full/, SKIP gemini) ==
    full generations: n=200 models={'groq': 100, 'mistral': 100}
    full judgments:   n=60 judge_models={'mistral': 60}
    full paraphrases: n=57 paraphraser_models={'mistral': 30, 'groq': 27}
    full-run requests INSIDE probe window [2026-09-25T03:50:28+00:00 -> 2026-09-29T18:47:00+00:00 UTC]:
      gemini generations in-window: 0; gemini judgments in-window: 0 (expect 0, SKIP)
      groq generations in-window: 100; groq judgments in-window: 0
      mistral generations in-window: 100; mistral judgments in-window: 60
    in-window full-run per-PDT-day counts (day, model): {('2026-09-25', 'groq'): 98, ('2026-09-25', 'mistral'): 98, ('2026-09-27', 'groq'): 2, ('2026-09-27', 'mistral'): 62}

    == (e3) filedrawer gemini log spot-check ==
    filedrawer raw_predictions.jsonl: n=700 models={'gemini-flash-lite-latest': 700}
      ts range UTC: 2026-09-24T09:01:47.228649+00:00 .. 2026-09-27T17:55:40.725450+00:00
      ts range PDT: 2026-09-24T02:01:47.228649-07:00 .. 2026-09-27T10:55:40.725450-07:00
      rows inside probe window: 300
      in-window per-PDT-day: {'2026-09-27': 300}

    == (e4) specbench gemini log evidence ==
      specbench/pilot/model_testing/raw_responses.jsonl: n=105, model=gemini-flash-lite-latest, in_window=105, in-window per-PDT-day={'2026-09-25': 105}, in-window HTTP-429 errors=33
      specbench/build/eval/responses_ablation.jsonl: n=130, model=gemini-flash-lite-latest, in_window=130, in-window per-PDT-day={'2026-09-25': 130}, in-window HTTP-429 errors=4
      note: specbench gemini 429s are direct contemporaneous evidence of shared-credential pressure on the SAME day the probe saw its 9/25 dirty day

    == DONE ==

### R2-2 block permutation replacing Fisher p=0.0084 (script: analysis_blockperm.py)
Result: permutation one-sided p = 0.3608 (2000 perms, seed 20260930, blocks = (PDT day, 3h-bin), 19/29 blocks mixed, 268/302 rounds in mixed blocks). The round-1 groq-429 elevation (66/151 vs 45/151, Fisher p=0.0084) VANISHES after conditioning on day/block: fully explained by day-level co-clustering (slow gemini rounds pile on dirty days 09-25/09-27 when groq 429s were high anyway). No within-block same-round association remains. Verdict: p-value reportable; caveat: permuted-diff distribution is coarse (21 distinct values) but p is far from any boundary.
Verbatim output:

    == ROUND RECONSTRUCTION (replicated from round 1) ==
    order=['groq', 'gemini', 'mistral'] offset=4 n_rounds=2200
    n_gemini_slow_rounds = 151
    n_control_rounds = 151 (seed=20260929)

    == DESCRIPTIVE (always reported) ==
    slow rounds:   groq errored 66/151 = 43.71% (of which http_429: 66)
    control rounds: groq errored 45/151 = 29.80% (of which http_429: 45)
    observed diff D_obs = 0.1391
    NOTE: control matched on PDT hour-of-day only, NOT on day; residual day-level confounding remains possible.

    == BLOCK STRUCTURE ==
    n_blocks_total = 29, n_mixed_blocks = 19 (65.5%)
    rounds in mixed blocks = 268/302 (88.7%)
    mixed-block label composition (block: n_slow/n_control):
      ('2026-09-25', 1): 4/6
      ('2026-09-25', 2): 17/5
      ('2026-09-25', 3): 15/7
      ('2026-09-25', 4): 2/9
      ('2026-09-26', 0): 2/2
      ('2026-09-26', 2): 3/10
      ('2026-09-26', 4): 5/26
      ('2026-09-26', 6): 1/2
      ('2026-09-27', 1): 4/4
      ('2026-09-27', 2): 15/12
      ('2026-09-27', 3): 1/2
      ('2026-09-28', 1): 11/1
      ('2026-09-28', 3): 19/3
      ('2026-09-28', 4): 31/2
      ('2026-09-28', 5): 3/3
      ('2026-09-28', 7): 2/3
      ('2026-09-29', 1): 2/5
      ('2026-09-29', 2): 4/12
      ('2026-09-29', 3): 3/10

    == BLOCK PERMUTATION TEST ==
    n_perm=2000 seed=20260930 blocks=(PDT day, 3h-bin)
    permutation diff distribution: min=-0.0066 median=0.1126 max=0.2583
    n_perm_with_diff>=D_obs = 721/2000
    permutation one-sided p = 0.3608
    distinct permuted diffs = 21
    VERDICT: permutation p-value is reportable, with the caveat that the permuted-diff distribution is coarse (21 distinct values: most blocks have extreme slow/control ratios, e.g. ('2026-09-28',4): 31/2). The p-value is far from any boundary, so coarseness does not change the conclusion.
    INTERPRETATION: after conditioning on (PDT day, 3h-bin), the round-1 groq-429 elevation (Fisher one-sided p=0.0084) vanishes (permutation p=0.3608). The elevation was fully explained by day/block-level co-clustering: slow gemini rounds cluster on dirty days (09-25, 09-27) when groq 429s were high anyway. No evidence of within-block same-round association remains.

    == DONE ==

### R2-3 typo checks (script: analysis_typo_checks.py)
  T1: ttft==t_first_line is 151/151 (slow) and 1396/1396 (non-slow); round-1 ledger's "1395/1395" was a TYPO (non-slow = 1547-151 = 1396, not 1395). Fraction still 1.0000; no null/unequal rows.
  T2: new-schema successful gemini = 774 (OLD = 773, sum 1547). The "773" in captions/text is wrong; use 774 everywhere.
  T3: 12h-bin slow-rate minimum = 2.33% b5 - confirmed.
  T4: DISCREPANCY vs parent expectation: connection subsample (3462 new-schema rows) actual ts span = 58.57 h = 2.44 d (all variants ~58.57 h), not parent's expected ~57.7 h. Old text "2.6 d" is wrong either way; use 58.6 h / 2.4 d.
Verbatim output:

    == SANITY ==
    total_rows: 6604
    gemini successful rows (error null, ttft not null): 1547

    == T1: t_first_line_ms == ttft_ms (successful gemini) ==
    n_slow=151 n_nonslow=1396 sum=1547
    slow: ttft==t_first_line 151/151; t_first_line null 0; unequal-nonnull 0
    nonslow: ttft==t_first_line 1396/1396; t_first_line null 0; unequal-nonnull 0
    rows with both fields non-null: 1547 (round-1 compared these)

    == T2: new-schema successful gemini count ==
    OLD (no dns_ms) successful gemini: 773
    NEW (dns_ms set)  successful gemini: 774
    sum = 1547 (expect 1547)
    round-1 schema-split line wrote OLD n=773, NEW n=774. Use the recomputed pair above; fix every 773/774 mix in text/captions.

    == T3: 12h-bin slow-rate minimum (successful gemini) ==
    b0: slow=20/184=10.87% (bin start UTC 09-25T03:50)
    b1: slow=19/84=22.62% (bin start UTC 09-25T15:50)
    b2: slow=6/178=3.37% (bin start UTC 09-26T03:50)
    b3: slow=6/241=2.49% (bin start UTC 09-26T15:50)
    b4: slow=19/231=8.23% (bin start UTC 09-27T03:50)
    b5: slow=1/43=2.33% (bin start UTC 09-27T15:50)
    b6: slow=15/109=13.76% (bin start UTC 09-28T03:50)
    b7: slow=53/184=28.80% (bin start UTC 09-28T15:50)
    b8: slow=9/233=3.86% (bin start UTC 09-29T03:50)
    b9: slow=3/60=5.00% (bin start UTC 09-29T15:50)
    minimum slow-rate bin: b5 = 2.33% (expect 2.33% b5)

    == T4: connection-phase subsample ts span ==
    new-schema rows (all providers): 3462 (expect 3462)
    ts span: 58.57 hours = 2.44 days
      from 2026-09-27T08:13:41.155140+00:00 to 2026-09-29T18:47:58.920083+00:00 (UTC)
    expect ~57.7 h = 2.4 d; old text '2.6 d' was wrong

    == DONE ==

### R2-4 round-2 figures (script: gen_figs_quota2.py; figs: fig/fig_quota_daily.pdf, fig/fig_quota_mixture.pdf; sidecar: fig_numbers_quota2.json)
All plotted numbers printed to stdout and written to the sidecar; no hand-typed values.
Verbatim output:

    == fig_quota_daily plotted numbers (Gemini, per PDT day) ==
    2026-09-24: n=66 n429=59 rate=89.39% first429_cum=1 first_is_429=True PARTIAL
    2026-09-25: n=480 n429=207 rate=43.12% first429_cum=264 first_is_429=False
    2026-09-26: n=480 n429=0 rate=0.00% first429_cum=None first_is_429=False
    2026-09-27: n=471 n429=254 rate=53.93% first429_cum=197 first_is_429=False
    2026-09-28: n=472 n429=0 rate=0.00% first429_cum=None first_is_429=False
    2026-09-29: n=234 n429=0 rate=0.00% first429_cum=None first_is_429=False PARTIAL
    wrote paper/fig/fig_quota_daily.pdf

    == fig_quota_mixture plotted numbers (Gemini hourly 429 %) ==
    h00: pooled=0.00% dirty_only=0.00% clean_only=0.00%
    h01: pooled=0.00% dirty_only=0.00% clean_only=0.00%
    h02: pooled=0.00% dirty_only=0.00% clean_only=0.00%
    h03: pooled=0.00% dirty_only=0.00% clean_only=0.00%
    h04: pooled=0.00% dirty_only=0.00% clean_only=0.00%
    h05: pooled=0.00% dirty_only=0.00% clean_only=0.00%
    h06: pooled=0.00% dirty_only=0.00% clean_only=0.00%
    h07: pooled=0.00% dirty_only=0.00% clean_only=0.00%
    h08: pooled=0.00% dirty_only=0.00% clean_only=0.00%
    h09: pooled=0.00% dirty_only=0.00% clean_only=0.00%
    h10: pooled=17.53% dirty_only=43.59% clean_only=0.00%
    h11: pooled=18.75% dirty_only=46.15% clean_only=0.00%
    h12: pooled=23.75% dirty_only=46.34% clean_only=0.00%
    h13: pooled=44.30% dirty_only=87.50% clean_only=0.00%
    h14: pooled=46.84% dirty_only=94.87% clean_only=0.00%
    h15: pooled=46.84% dirty_only=90.24% clean_only=0.00%
    h16: pooled=45.57% dirty_only=92.31% clean_only=0.00%
    h17: pooled=45.68% dirty_only=90.24% clean_only=0.00%
    h18: pooled=46.84% dirty_only=94.87% clean_only=0.00%
    h19: pooled=49.38% dirty_only=97.56% clean_only=0.00%
    h20: pooled=47.67% dirty_only=89.13% clean_only=0.00%
    h21: pooled=55.00% dirty_only=91.67% clean_only=0.00%
    h22: pooled=55.56% dirty_only=93.22% clean_only=0.00%
    h23: pooled=57.14% dirty_only=96.55% clean_only=0.00%
    wrote paper/fig/fig_quota_mixture.pdf

    wrote paper/fig_numbers_quota2.json
    == DONE ==

### R2-1 addendum (e5, same script re-run with burn-arithmetic block)
- filedrawer gemini rows on PDT 2026-09-24 before probe start (20:50 PDT): 400
- judge pilot gemini requests on PDT 2026-09-24 (01:24-02:02 PDT): 98
- combined = 498 vs Gemini 429-body limit = 500 generate_content_free_tier_requests/day
- Caveats: assumes quota day is PDT-calendar (or equivalent) AND shared credential across filedrawer/judge/probe; logs prove contemporaneous gemini traffic on shared infra, not same-key identity. Corroboration, not proof.

## Round 3 (2026-09-30) — incident reclassification + quota-window semantics (script: paper/analysis_round3.py; numbers: paper/round3_numbers.md; figs: gen_figs_rev.py, gen_figs_quota2.py)

Run: `python3 paper/analysis_round3.py`, exit 0, T1 all PASS. Verbatim key
outputs (full detail in `round3_numbers.md`):

### T1 Gemini per-PDT-day table (independent recomputation) — ALL PASS
    2026-09-24: total=66  ok=7    429=59  5xx=0   timeout=0  slow=0   PASS
    2026-09-25: total=480 ok=264  429=207 5xx=8   timeout=1  slow=40  PASS
    2026-09-26: total=480 ok=479  429=0   5xx=0   timeout=0  slow=11  PASS
    2026-09-27: total=471 ok=214  429=254 5xx=0   timeout=3  slow=20  PASS
    2026-09-28: total=472 ok=354  429=0   5xx=107 timeout=11 slow=71  PASS
    2026-09-29: total=234 ok=229  429=0   5xx=5   timeout=0  slow=9   PASS
All-5xx total = 120 (expected 120) PASS; all-timeout total = 16 (expected
16) PASS; 16 timeouts' total_ms all in 90,194–90,501 ms.

### T2a 09-28 incident time structure
00–11 PDT: 236 req / 135 ok / 90 5xx / 11 timeout (429=0) — matches
expectation exactly. 5xx peak hours 08 (20), 06 (19), 07 (19); slow peak
hours 12 (14), 11 (10), 14 (9). Pearson(hourly 5xx, hourly slow) = −0.068
→ two sequential phases (5xx storm 05–10h, slow tail 10–14h), not one bad
hour.

### T2b Groq 09-26 binning check
PDT day: n=480, ok=357, 429=123, rate=25.62%. UTC day: n=480, ok=331,
429=149, rate=31.04%. Root cause of the round-2 error: 331 is the
UTC-binned success count, previously mixed with PDT-binned rate/n.

### T2c quota-window semantics
Groq hourly 429 rate: min 27.50% (h12), max 48.15% (h19), never 100%.
Gemini dirty-day 13–23h: 87.50%–97.56%, never 100%; 09-25 dirty window has
10 interleaved successes in 217 requests (4.6%). Dirty-day 429s stop at
23:56–23:58, resume ~00:00–00:02 PDT → day-shaped envelope but
rolling-window/token-bucket refusal mechanism.

### T2d co-consumer alignment (logs read-only)
09-24: judge pilot 98 (01:24–01:53 PDT) + filedrawer 400 (02:01–02:43 PDT)
= 498 vs 500 (gap 2 retained). 09-25: specbench 235 rows are mixed-model
(gemini 45 / groq 35 / mistral 155); timestamp-aligned pre-wall total ≈
probe 263 + specbench ≈42 ≈ 305 — the old 235+264≈499 claim is withdrawn.
specbench's 37 own 429s = 33 Groq + 4 Gemini; first specbench Gemini 429
13:32:30 PDT (after probe's first 429 at 13:10:58 PDT, cum #264).
09-27: filedrawer 300, 279 pre-wall + probe 196 = 475 (naive 497
overcounts).

### T2e 429-body coverage
Groq 433/797, Gemini 254/520, Mistral 1/1 rows with non-empty error_body.

### T2f Kaplan–Meier (16 timeouts right-censored at ~90s)
KM p50 = 1,113 ms; p90 = 11,768 ms; p95 = 24,779 ms; p99 NOT
point-identifiable (KM P(T>90s) = 0.0102; longest completed 82,679 ms).
Empirical p99 over 1,547 completions = 46,645 ms.

### T2g Groq design-flaw arithmetic
Mean 631.3 tokens/successful request (prompt 95.0 + completion 536.3);
200,000/631.3 ≈ 316.8 requests/day < 480/day cadence → 1.52×
oversubscription.

### T2h schema slow fractions
NEW 100/774 = 12.92% [10.74%, 15.47%]; OLD 51/773 = 6.60% [5.05%, 8.57%];
CIs non-overlapping.

### T2i paper.tex phrasing check (pre-edit; all scrubbed in round 3)
"honest" 11×, "registered finding" 2× (L50, L149), "the our earlier
headline" typo at L46, "short-lived dynamic surrogates" at L844 —
addressed: "honest" ≤3 neutral uses, "registered finding" 0, typo fixed,
Data Availability clarified (ordinary shared free-tier keys; surrogates
only the no-secrets mechanism).

### Round-3 figure rebuilds (scripts: gen_figs_rev.py, gen_figs_quota2.py)
- fig_quota_daily.pdf: 09-28 in incident purple with 5xx/timeout/slow
  annotation; legend quota-dirty / incident / quiet / partial; first-429
  notes in black above bars (white-in-bar text was unreadable past bar
  edges); title shortened to fit.
- fig_quota_mixture.pdf: series regrouped to quota-dirty-only (09-24/25/27)
  vs all-other-days (09-26/28/29); sidecar keys renamed
  (quota_dirty_days_only / other_days_only; provider_incident_day).
- fig_success_curve.pdf: t=10 s annotation moved inside axes (was clipped).
- fig_gemini_hourly_tail.pdf: panel (a) top-3 labels spread with leader
  arrows; panel (b) instrumentation label moved right of dashed line.
All plotted numbers printed to stdout; no hand-typed values.
