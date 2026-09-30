# Response to Reviewers — Major Revision

Manuscript: "Client-Side Measurement of Free-Tier LLM Inference: Tail Latency,
Quota Failures, and Reasoning Overhead" (anonymous, review).
All numbers below are script-generated; see `changed_numbers.md` for the
script-to-number mapping.

---

## 1. Throttling analysis must treat 429/timeout as censored/failed outcomes (§4.6, Fig. 3)

**Change.** Rewrote the throttling section around censored outcomes over ALL
requests. Gemini 00:00-09:00 PDT: P(bad|all) = 8.7% [7.1, 10.6] (86/990);
10:00-23:00 PDT: 49.5% [46.7, 52.4] (601/1,213). The old success-only
"2.3% vs 10.5%" comparison is removed: it can be produced mechanically by
reject-instead-of-queue and is invalid. New conclusion: daytime service is
overall much worse; the counterfactual latency of rejected requests is
unobservable, so no throttling/tail-decoupling claim is made. Groq: night bad
38.5% / day bad 34.6% with slow|success ~0.1-0.3%; aggressive rejection
coexists with almost no slow successes, reported without a causal claim.
**Script:** `paper/analysis_censored_throttle.py`.

## 2. 429 forensics: whose quota is it? (§4.6, Fig. 4)

**Change.** Groq 429s are our own 200k/day token-quota exhaustion (all 433
captured bodies: daily token quota, limit 200,000, Used/Limit median
0.997675); stated plainly as a client-side quota, with Groq tail results
conditional on operating near quota. Gemini 429s are the free-tier
`generate_content_free_tier_requests` quota (limit 500): 0% at 00-09 PDT
rising to 55-57% at 21-23 PDT, but episodic by day (zero 429s on 09-26,
09-28, 09-29), so the "daytime window" is qualified as episodic, not a daily
pattern. Gemini bodies reveal the served model as `gemini-3.5-flash-lite`
(requested alias `gemini-flash-lite-latest`): the alias limitation is
disclosed. Mistral's single 429 is a genuine provider-side
`backend_out_of_capacity` (contrast case).
**Script:** `paper/analysis_429_forensics.py`.

## 3. Diurnal/tail structure: drop "no diurnal variation" and "persistent" (§4.7, Fig. 5)

**Change.** New story: the tail is episodic/bursty and temporally clustered.
12h slow-sample bins swing 22.6% → 3.4% → 2.5% → ... → 28.8% → 3.9%; worst
hourly tails at 12:00 PDT (31.6% slow, p90 25.2 s), 14:00 (27.8%), 13:00
(26.3%), 11:00 (23.6%), 06:00 (21.3%). Fig. 5 redrawn as hourly p90 TTFT +
hourly >10 s fraction, plus the 12h slow-rate time series with Wilson 95%
CIs. Old/new schema tail gap reported: 51/773 = 6.60% [5.05, 8.57] vs
100/774 = 12.92% [10.74, 15.47]; the instrumentation change (derived from
the snapshot at 2026-09-27T08:13:41Z) falls mid-bin and the first
fully-new-schema bin is only 2.33% slow, so no simple step-change story.
**Scripts:** `paper/analysis_tail_timeseries.py`, `paper/gen_figs_rev.py`.

## 4. Attribution of slow samples: soften "server-side" (§4.7)

**Change.** Claims now rest on what the data support: on slow samples the
first byte is late by the full amount (`t_first_line_ms` equals `ttft_ms` on
100% of Gemini rows) while independent pre-probe handshake diagnostics are
identical slow vs non-slow. Phrased as "the delay accumulates before the
first byte, downstream of the client-observed handshake." Explicitly lists
what is NOT ruled out: request upload, TCP RTO, provider edge/frontend
queueing. Same-round pairing: when Gemini is slow, same-round Groq/Mistral
are not slow (0/151 peers >10 s; peer medians match hour-matched control):
no latency contagion. Only signal: Groq 429 error-rate elevation in slow
rounds (43.7% vs 29.8%, one-sided Fisher p=0.0084), reported with the caveat
that the control is hour-matched only (not day-matched); no mechanism
claimed.
**Script:** `paper/analysis_consistency.py`.

## 5. All-request success curves (new §4.4, new Fig. 2)

**Change.** Added P(first visible token within t) over ALL requests, counting
429/timeout as never-arriving. t=2 s: 0.5642 (Gemini), 0.6314 (Groq),
0.9886 (Mistral); t=10 s: 0.6337, 0.6364, 0.9982. Figure annotations are
generated from the sidecar, not hard-coded.
**Scripts:** `paper/analysis_success_curve_bootstrap.py`,
`paper/gen_figs_rev.py`; sidecar `paper/fig_numbers_success_curve.json`.

## 6. Uncertainty: block-bootstrap CIs (§4.2, §4.7, Limitations)

**Change.** 95% block-bootstrap CIs (3h blocks, 2000 replicates, seed
20260929) for medians, p99s, slow fraction: Gemini median 946.0
[916.2, 997.3]; Groq 1137.6 [1106.2, 1168.7]; Mistral 645.8 [629.6, 664.0];
Gemini p99 44,796.3 [31,662.8, 61,777.5] (wide); Gemini slow fraction
0.0976 [0.0505, 0.1597] (wide). Tail clustering: 151 slow samples, 3h-block
VMR 11.89, top-3 blocks hold 43.7%. Limitations state the Gemini p99 and
slow-fraction CIs are wide and slow samples are not iid.
**Script:** `paper/analysis_slow_samples.py`.

## 7. Method corrections (§3)

**Change.** (a) "Chunk" = one SSE `data:` event, not a token; Groq's 504
reasoning chunks are 504 SSE events with reasoning deltas (median 574 ms
[545.3, 590.6], ~half of visible TTFT). (b) ~0.1 ms ITL values are a
client-buffering/SSE-coalescing artifact (multiple events per TCP read),
stated explicitly. (c) Probing is serial per provider, not simultaneous; a
round can exceed 3 min: 2 genuine overlaps (38.7 s, 31.2 s, 2026-09-28) plus
2 timestamp inversions at round boundaries; cron start gaps median 180.5 s
(p5 118.8, p95 242.6). (d) Connection diagnostics are separate pre-probe
handshakes, not the main request's handshake. (e) Shared-credential
limitation disclosed (`custom.groq`, `custom.gemini2` also used by
`llm-judge-selfpref`). (f) Groq `gpt-oss-20b` used default reasoning effort
(not set); Gemini thinking-token counts not recorded, and Gemini not
streaming thinking is not described as "no reasoning." (g) Temperature=0 and
max_tokens=1024 on all three providers.

## 8. Consistency fixes (Tables 1-2, §4.5, Fig. 4)

**Change.** Mistral: 2,201 total = 2,199 success (99.9%) + 1 HTTP 429 + 1
`RemoteDisconnected` exception; the old "2200 (100.0%)" corrected with an
"other" row. Connection share uses median-of-ratios everywhere: 0.7%
(Gemini slow), 11.9% (Groq), 13.3% (Gemini), 20.3% (Mistral); wording fixed
from "X% of median TTFT" to "median per-sample share of TTFT"; the figure's
0.55% recomputed to 0.7%. 429-hour wording replaced with the full shape: 0%
at 00-09, ~18% at 10:00 rising to 55-57% at 21-23, episodic by day.

## 9. Minor fixes (captions, phrasing, abstract)

**Change.** Fig. 2 caption Left/Right → Top/Bottom; `TTFT..` → `TTFT.`;
deleted "true token streamers"; weakened "similarly tight," "body matches,"
"most surprising non-finding"; paper abstract weakens the
attribution/throttling/diurnal claims (the registered abstract file is
untouched). Title changed to "Client-Side Measurement of Free-Tier LLM
Inference: Tail Latency, Quota Failures, and Reasoning Overhead" (no
server-side overclaim).

## 10. Citations (refs.bib)

**Change.** Dean & Barroso "The Tail at Scale" cites the verified full-text
URL (https://cacm.acm.org/magazines/2013/2/160173-the-tail-at-scale/fulltext)
with full bibliographic details. LLMPerf:
https://github.com/ray-project/llmperf (verified; noted archived).
Artificial Analysis: https://artificialanalysis.ai (verified). RIPE Atlas
CCR 2015 paper now carries its verified DOI 10.1145/2805789.2805796. Every
citation has a genuine verified arXiv ID, DOI, or URL.

## 11. Figures produced/updated

**Change.** (1) Fig. 2 (success curves): new, annotations from sidecar.
(2) Fig. 5 (hourly tail): redrawn as hourly p90 + >10 s fraction with 12h
time-series panel; instrumentation line derived from snapshot (x=4.366).
(3) Fig. 4 (429 hourly): per-day episodic panel with zero-429 days derived
from sidecar. (4) Fig. 3 (connection breakdown): 0.55% → 0.7%
(median-of-ratios). (5) All figure scripts read the snapshot/sidecars and
print plotted numbers; no hand-typed data. (6) Superseded figures
(`fig_diurnal.pdf`, `fig_429_heatmap.pdf`) deleted.

## 12. changed_numbers.md

**Change.** `paper/changed_numbers.md` maps every changed number to its
generating script and exact output line. Removed values are listed
explicitly.

## 13. Build and reproducibility

**Change.** `paper/paper.tex` compiles cleanly (pdflatex + bibtex + 2x
pdflatex, zero errors, zero undefined references/citations, no `[?]`):
15 pages. Data Availability promises release now with `[REPO_URL]` and
`[ZENODO_DOI]` placeholders, states no credentials are included, and
excludes live `data/probe.jsonl`. Frozen inputs verified unmodified
(`data/snapshot_20260929.jsonl`: 6,604 rows; `abstract_draft_v5_20260929.md`).
Local build only; nothing uploaded or published.

---

# Round 2 — Response to Second-Round Review (2026-09-30)

Manuscript title (restored to the registered HotCRP title verbatim):
"Client-Side Measurement of Free-Tier LLM Inference: Server-Side TTFT Tails
and Reasoning Overhead across Three Providers" (anonymous, review).
All numbers below are script-generated; see `changed_numbers.md` (Round 2
section) for the script-to-number mapping.

## Major issue 1: Gemini 429s are self-inflicted quota exhaustion

**Reviewer.** The Gemini 429s are likely self-inflicted: 500/day free limit
vs the probe's ~480/day plus a shared credential; 0% at 00-09 then climbing;
some days 43-54%, three days zero; the 21-23h "55-57%" is an average of
~100% dirty days with 0% clean days. The day/night comparison and the
"providers should disclose queueing signals" recommendation lack basis, and
Groq got a self-inflicted attribution while Gemini did not — inconsistent.

**Change.** We agree, and §4.6 is rewritten as quota forensics (subsection
"429 forensics: our own quota exhaustion, episodic by day",
`\label{sec:429}`), not a provider-degradation story:
(a) Per-day cumulative-since-reset analysis (Table~\ref{tab:gemini-daily},
Fig.~\ref{fig:quota-daily}): on 09-24 the probe's very first request of the
window (window opens 20:50 PDT, partial day) is already a 429; on 09-25 the
first 429 arrives at the probe's own cumulative 264th request of the day;
on 09-27, at the 197th. The probe sends ~480 requests/day and can never
exhaust the 500/day limit alone — two fully clean days prove it — so
first-429s arriving far below 500 mathematically require a co-consumer.
(b) The cross-experiment logs supply the co-consumer: the
`llm-judge-selfpref` pilot made 98 Gemini requests on 09-24 01:24-02:02 PDT
(20 generations + 78 judgments) and `filedrawer` made 400
`gemini-flash-lite-latest` calls on 09-24 before 20:50 PDT — 498 of the 500
daily free-tier requests, explaining the already-exhausted quota at window
open. (c) The smooth aggregate hourly 429 "gradient" is shown to be a
mixture artifact: three dirty days (09-24/25/27, 43-97% at 10:00-23:00 PDT)
averaged with three clean days (flat 0% every hour)
(Fig.~\ref{fig:quota-mixture}). (d) The previous draft's headline — Gemini
daytime service much worse than nighttime, P(bad outcome) 49.5% vs 8.7%
counting refusals as failures — is explicitly withdrawn (abstract, intro,
§\ref{sec:429} "Retraction" paragraph, conclusion); on the two clean days
the day/night slow fractions among successful requests show no consistent
pattern (2.51% vs 2.14% on 09-26; 14.95% vs 22.27% on 09-28). (e) The
provider-blaming "providers should disclose queueing signals" discussion is
deleted. (f) Honest caveat, stated in §\ref{sec:429} and Limitations: the
logs prove concurrent Gemini API traffic on the same machine, not same-key
identity, and the PDT-calendar-day quota-reset assumption for the specific
`generate_content_free_tier_requests` metric is unconfirmed by official
documentation; the 498/500 arithmetic is corroboration, not proof.
**Scripts:** `paper/analysis_quota_forensics2.py`; sidecar
`paper/fig_numbers_quota2.json`.

## Major issue 2: first-byte evidence chain has three gaps

**Reviewer.** The pre-handshake is an independent connection, not the main
request's connection; "first byte" is the first SSE line, not the HTTP
response headers, so pre-admission queueing vs post-admission slow
generation cannot be distinguished without time-to-headers; on Gemini
`t_first_line ≡ ttft` is tautological and carries no information.

**Change.** All three gaps are now disclosed explicitly in Methodology
(§\ref{sec:method}, paragraph "Three first-byte measurement gaps"): (a) the
connection-phase diagnostics are separate lightweight pre-probe handshakes
on an independent connection — a normal pre-probe cannot exonerate the main
request's handshake; (b) "first byte" is the first SSE `data:` line, not
HTTP response headers — we cannot distinguish pre-admission queueing from
post-admission slow generation, and no time-to-headers was recorded;
(c) on Gemini `t_first_line_ms` equals `ttft_ms` on 100% of rows (151/151
slow, 1,396/1,396 non-slow), which is expected because no reasoning or
heartbeat events precede content on that endpoint — the identity carries no
evidential weight. The conclusion is downgraded to purely descriptive
(§\ref{sec:tail}): the delay accrues between the independent pre-probe
handshake and the first SSE line of the main request; it rules out a
stretching connection phase and nothing else (main-request handshake,
upload stalls, TCP retransmissions, provider-edge queueing all explicitly
not ruled out). No server-side mechanism is claimed. The fixed probe order
(Groq, Gemini, Mistral) is disclosed as a limitation that cannot be fixed
retroactively (§\ref{sec:method}, §\ref{sec:limit}); order randomization is
future work.

## Major issue 3: Fisher p=0.0084 underestimates the p-value (clustered samples)

**Reviewer.** Slow samples are clustered (VMR 11.89) and the control was only
hour-matched, so the Fisher p-value is underestimated.

**Change.** Replaced with a block permutation test: slow/control labels
permuted within (PDT day × 3h-bin) blocks, 2,000 replicates, seed 20260930
(§\ref{sec:tail}, "Same-round pairing" paragraph). Result: p = 0.3608, not
significant — after conditioning on day and block, the Groq-429 elevation
(66/151 = 43.7% in slow rounds vs 45/151 = 29.8% in controls) vanishes. The
elevation is day-level co-clustering: slow Gemini rounds pile on the
quota-dirty days 09-25 and 09-27, when Groq 429s were high anyway. The
original Fisher p=0.0084 is no longer cited as evidence anywhere in the
paper; the elevation is reported as purely descriptive with no mechanism
claimed. **Script:** `paper/analysis_blockperm.py`.

## Major issue 4: schema-change confounding in the old/new slow-fraction split

**Reviewer.** The old schema 6.6% [5.05, 8.57] vs new schema 12.9%
[10.74, 15.47] have non-overlapping CIs, and the new schema added a
same-endpoint pre-probe handshake — a potential confounder.

**Change.** Honestly discussed as an instrumentation confounder
(§\ref{sec:temporal}, "The tail is episodic and bursty", and
§\ref{sec:limit} "Schema confounding"): the 2026-09-27 instrumentation
change falls mid-bin, the first fully new-schema 12h bin is only 2.33%
slow, and the body medians barely moved (908.7 vs 998.5 ms) while the tail
split — so there is no simple step-change story. Any trend or step-change
interpretation is withdrawn; the episodes are described as consistent with
provider-side dynamics that our client-side vantage point cannot isolate.

## Data typos fixed (all script-verified, see changed_numbers.md)

1. 12h-bin slow-rate minimum is **2.33%** (bin b5), not 2.5%; the paper now
   says "2.3% to 28.8%" consistently (abstract, intro, §\ref{sec:temporal},
   Fig.~\ref{fig:hourly-tail} caption). (The 2.5% in the bin list is bin
   b3's correct rounding of 2.49%.)
2. New-schema successful Gemini = **774**, not 773 (old schema 773; sum
   1547). The schema split now reads 51/773 = 6.60% vs 100/774 = 12.92%.
3. `t_first_line == ttft` identity: **151/151** slow and **1,396/1,396**
   non-slow (sum 1,547); the old "1395/1395" was a ledger typo.
4. Connection-phase subsample span: **58.6 h = 2.4 days** (3,462 new-schema
   rows), not "2.6 d" (§\ref{sec:method}).
5. Per-day 429 table now marks partial days explicitly: 09-24 from 20:50
   PDT, 09-29 through 11:47 PDT (Table~\ref{tab:gemini-daily},
   Fig.~\ref{fig:quota-daily} caption).
6. "Overnight (00:00-09:00 PDT)" renamed: 05:00-09:00 is inside the elevated
   slow window, so "overnight" was a misnomer; neutral clock labels are used
   throughout.
7. Groq 151k-206k/day burn vs the shared-credential caveat is now stated
   plainly per the ledger evidence (§\ref{sec:429}): our measured burn
   (successful rows only) sits at/just under the 200k cap and matches the
   provider's used counter, but the second experiment's 100 in-window Groq
   requests (98 on 09-25) also count against the same envelope, so the
   provider's counter cannot be fully reconciled from our side — with the
   explicit caveat that the quota presumably resets on Groq's own (likely
   UTC-midnight) boundary while we bin by PDT.

## Minor issues

- **Fixed probe order** disclosed as a limitation (§\ref{sec:method},
  §\ref{sec:limit}); cannot be fixed retroactively.
- **Table 2** (Table~\ref{tab:chunks}): the sub-millisecond median
  inter-chunk gaps on Groq/Mistral are now `n/a` instead of an em-dash; the
  caption's artifact-omission note is retained. No em-dashes remain in the
  paper text (user preference); en-dashes in numeric/time ranges kept.
- **Artificial Analysis**: now cites the methodology page
  (https://artificialanalysis.ai/methodology/performance-benchmarking) with
  the continuous-measurement note (standard workloads 8×/day, ~every 3 h;
  published metrics are the 72 h median) — verified live 2026-09-30.
- **ref[6]**: replaced the 2.5 Flash-Lite doc with the served model's page,
  `gemini-3.5-flash-lite`
  (https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite);
  the note states the served-model string was read from HTTP 429 error
  bodies — verified live 2026-09-30.
- **Tail at Scale**: DOI updated to 10.1145/2408776.2408794; the old
  "DOI did not resolve" note deleted; the verified CACM fulltext URL is kept
  alongside (fulltext page verified live 2026-09-30; direct doi.org
  resolution is bot-blocked, HTTP 403).
- **Revision traces cleaned**: "interim frozen snapshot" wording deleted;
  "overnight" renamed (above); no `\todo`/commented-out draft text remains.
- **Title**: restored to the registered HotCRP title verbatim
  ("Client-Side Measurement of Free-Tier LLM Inference: Server-Side TTFT
  Tails and Reasoning Overhead across Three Providers"); the Round-1
  retitle is reverted since the title is locked by abstract registration.

## Round-2 build and reproducibility

`paper/paper.tex` compiles cleanly (pdflatex + bibtex + 2x pdflatex, zero
errors, zero undefined references/citations, no `[?]`): 17 pages (≤ 20
pages of technical content). PDF metadata carries no author information
(double-blind; `pdfinfo` shows no Author field). Frozen inputs untouched
(`data/snapshot_20260929.jsonl`: 6,604 rows). Local build only; nothing
uploaded to HotCRP, GitHub, or Zenodo.

# Round 3 — Response to Third-Round Review (2026-09-30)

Manuscript title: unchanged (registered HotCRP title kept verbatim, review
is double-blind). All numbers below are script-generated by
`paper/analysis_round3.py` (run 2026-09-30, exit 0, T1 all PASS); see
`changed_numbers.md` (Round 3 section) and `revision_results_ledger.md`
(Round 3 section) for the script-to-number mapping. The registered title's
"server-side" wording is explicitly scoped in the Introduction: the paper
claims client-observed attribution boundaries, not specific server-side
mechanisms (title itself unchanged because it is locked by registration).

## Major issue 1: 09-28 was mislabeled a "clean day" — it is a provider-side incident day

The round-2 draft called 09-28 a clean day because it has zero 429s. That
was wrong. 09-28 has 107 HTTP 5xx, 11 client timeouts, and 71 slow samples
(out of 472 requests), with zero 429s — three client-visible states the
paper now distinguishes explicitly (Abstract, §4.7): (i) quota-dirty days
(09-24/25/27, 429-dominated), (ii) the 09-28 provider-side incident, and
(iii) the single fully quiet day (09-26). The incident has two sequential
phases: a 5xx storm 06:00–09:00 PDT (19/19/20/19 per hour) followed by a
slow-tail event 11:00–14:00 PDT; Pearson(hourly 5xx, hourly slow) = −0.07,
so the two phases do not overlap. This is the genuine provider-side signal
the round-2 analysis missed while hunting for diurnal structure.
`fig_quota_daily.pdf` now colors 09-28 as an incident day (purple) with its
5xx/timeout/slow counts annotated, and `fig_quota_mixture.pdf` regroups the
series as quota-dirty days vs. all other days (09-26 quiet, 09-28 incident,
09-29 partial). All "clean day" labels for 09-28 are purged from text,
figures, legends, and alt-text.

## Major issue 2: Groq's 36.2% refusal rate is a probe design flaw, not a finding

Round-2 framed Groq's 36.2% 429 rate as a finding ("self-inflicted quota
exhaustion"). Round 3 goes further: it is a design flaw. At a measured mean
of 631.3 tokens per successful Groq request, the 200k/day token quota
supports only ~317 requests/day against the 480/day probe cadence — a
1.52× oversubscription baked into the design from day one. The paper now
states this in Methodology, reports Groq's 36.2% as what it is (our own
oversubscription, no analysis can fix it retroactively), and carries it as
a numbered limitation plus a lessons-learned item: meter your own quota
before claiming provider patterns.

## Major issue 3: co-consumer arithmetic corrected; 09-25 near-500 sum withdrawn

The round-2 "specbench 235 + probe 264 ≈ 499" claim used the wrong
specbench count (235 was all models; only 45 rows are Gemini, ≈42 API calls
before the wall) and is withdrawn. Corrected arithmetic (timestamp-aligned,
gaps retained): 09-24: judge pilot 98 + filedrawer 400 = 498 (gap 2 kept,
not hand-waved); 09-25: probe ≈263 + specbench ≈42 ≈ 305 identified,
leaving an unexplained gap (no near-500 sum claimed); 09-27: filedrawer 279
+ probe 196 = 475 (timestamp-aligned; naive 300+197=497 overcounts by 22).
The Abstract no longer carries the 09-25 burn arithmetic; it stays in the
forensics section with all caveats (same-key identity unproven; whether
refused requests count toward quotas is unknowable client-side).

## Major issue 4: quota-window semantics now carry an explicit assumption boundary

The 500/day figure comes from Gemini 429 response bodies
(`generate_content_free_tier_requests, limit: 500`, body coverage
254/520), not from official documentation, which was not found to state
the reset boundary. New evidence section: the refusal mechanism looks like
a rolling window or token bucket, not a hard gate — Groq's hourly 429 rate
ranges 27.5%–48.2% and never hits 100%; Gemini's dirty hours run
87%–97.6% with 10 interleaved successes on 09-25; dirty-day 429s stop at
23:56–23:58 and resume ~00:00–00:02 PDT. The forensics (cumulative counting
plus cross-log timestamp corroboration) is written to not depend on the
exact reset time, and a Limitations bullet states the boundary: any claim
of the form "the quota reset at midnight" would exceed client-side
verifiability. Groq's 09-26 success count corrected from 331 (UTC-day
binning, previously mixed with PDT-day rates) to 357 (PDT).

## Major issue 5: 16 timeouts now treated as right-censored (Kaplan–Meier)

The 16 client timeouts (~90.2–90.5 s, administrative censoring by design)
enter the TTFT analysis as right-censored observations: KM p50 = 1.1 s,
p90 = 11.8 s, p95 = 24.8 s; p99 is not point-identifiable (residual tail
mass past the longest completed observation, 82.7 s, is 1.02% > 1%). The
linear-interpolation p99 = 44.8 s [31.7, 61.8] s is kept as the practical
estimate (empirical p99 over 1,547 completions = 46.6 s), now labeled as
such. KM validity argument: the censoring time is a constant client
timeout independent of latent completion time, so independent censoring
holds by design; the stated limit is that KM sees nothing past 90 s.

## Major issue 6: tail section reworked — slow peak is the 09-28 incident, schema confound qualified

The old narrative ("slow samples cluster 09-25/27") is corrected: of 151
slow samples, 71 are on 09-28, 40 on 09-25, 20 on 09-27. The hourly-tail
figure's worst hours (12:00 31.6%, 14:00 27.8%, 13:00 26.3%) are the
incident's slow phase. The 09-28 12-h-bin "day/night" comparison (14.95%
vs 22.27%) is explicitly not a diurnal finding — it is incident-period
data. Only 09-26 survives as a fully quiet day (2.51% [1.08, 5.75] vs
2.14% [0.99, 4.60], n=1 day, descriptive). The new/old schema split is kept
(NEW 12.92% [10.74%, 15.47%] vs OLD 6.60% [5.05%, 8.57%], non-overlapping
CIs) but every claim is qualified: the instrumentation added a pre-probe
handshake, so schema is entangled with a potential same-endpoint warming
effect — a confounder that cannot be ruled out, and no trend/step-change
interpretation is offered.

## Major issue 7: figure repairs

- `fig_quota_daily.pdf`: reworked for the incident-day reclassification
  (purple incident bar with 107×5xx/11-timeout/71-slow annotation; legend
  "quota-exhausted (dirty) day / provider-incident day (09-28) / quiet day /
  partial day"; no "clean day" labels).
- `fig_quota_mixture.pdf`: regrouped (quota-dirty days vs all other days);
  legend no longer overlaps data; title updated.
- `fig_success_curve.pdf`: t=10 s annotation moved inside the axes (was
  clipped at the right edge).
- `fig_gemini_hourly_tail.pdf`: panel (a) top-3 labels spread with leader
  arrows (were stacked/overlapping at the top spine); panel (b)
  instrumentation label moved right of the dashed line (was struck through
  by it).
- The log-scale stacked connection-phase Figure 3 is replaced by a table
  (Table: per-sample conn share 11.9% Groq / 13.3% Gemini / 20.3% Mistral;
  Gemini slow 0.7%), with the pre-probe-connection caveat stated in text.

## Minor fixes

- "honest" scrubbed to ≤3 non-self-congratulatory uses; "registered
  finding" 0 occurrences; "the our earlier headline" typo fixed.
- Data Availability clarified: the keys were ordinary shared free-tier API
  keys (no per-request rotation); short-lived surrogates are only the
  no-secrets-storage mechanism. `[REPO_URL]`/`[ZENODO_DOI]` placeholders
  retained per instruction.
- Discussion lessons-learned now includes the Groq design flaw, the
  quota-window boundary, and the three client-visible failure states.

## Round-3 build and reproducibility

`paper/paper.tex` compiles cleanly (pdflatex → bibtex → pdflatex →
pdflatex): 0 errors, 0 undefined references/citations, no `[?]`.
19 pages total (≤ 20 pages of technical content). PDF metadata carries no
author information (double-blind; `pdfinfo` shows no Author field).
Frozen snapshot untouched (`data/snapshot_20260929.jsonl`: 6,604 rows).
Local build only; nothing uploaded to HotCRP, GitHub, or Zenodo.

## Alternative titles (for the user's decision — NOT written into paper.tex)

The title is locked by HotCRP abstract registration, so `paper.tex` keeps
the registered title verbatim. If the chairs permit a title tweak at
camera-ready (or for the arXiv version), three candidates:

1. "Client-Side Measurement of Free-Tier LLM Inference: Quota Forensics
   and the Limits of Client-Side Attribution" — keeps the registered
   stem, drops the overreaching "server-side".
2. "Measuring Free-Tier LLM Inference from the Client: 429 Forensics, a
   Provider-Side Incident, and the Slow-First-Byte Tail" — describes what
   the paper actually delivers.
3. "What 6,604 Probes Reveal about Free-Tier LLM Inference: Quota
   Exhaustion, a Provider Incident, and an Episodic Slow Tail" — narrative
   framing of the three client-visible states.
