# Public release file inventory — llm-perf-probe (final, 2026-09-30)
Prepared for user confirmation BEFORE any git push / Zenodo publish.
Secret scan 2026-09-30 (re-run after rounds 2-3): CLEAN — no API keys, tokens,
passwords, .env, .pem; snapshot has no key-like values; no vendored-package
PII beyond a package author email in xstring.tex (excluded from release);
paper.pdf metadata has no Author field (double-blind intact; Creator=LaTeX only).

Submitted manuscript: paper/paper.pdf, 19 pages, uploaded to HotCRP #286
(SIGMETRICS 2027 Fall) on 2026-09-30, status "ready for review".

## INCLUDE in public repo
- probe.py — measurement client (3 providers, serial rounds, SSE parsing)
- DESIGN.md — probe design notes
- data/snapshot_20260929.jsonl — FROZEN snapshot analyzed in the paper
  (6,604 rows; 2026-09-25 03:50:28 UTC to 2026-09-29 18:47:58 UTC)
- stats_20260929.py / stats_20260929.md — frozen-snapshot statistics (script + report)
- verification_20260929.md — verification notes for the frozen snapshot
- paper/paper.tex / paper/refs.bib / paper/fig/ — revised paper source (19 pp, acmsmall)
  - fig/: fig_429_hourly, fig_conn_breakdown, fig_gemini_hourly_tail,
    fig_gemini_tail, fig_quota_daily (R2), fig_quota_mixture (R2),
    fig_success_curve, fig_ttft_cdf (.pdf)
- paper/analysis_429_forensics.py — 429 body/header forensics (R1)
- paper/analysis_censored_throttle.py — censored (all-request) throttling analysis (R1)
- paper/analysis_consistency.py — cross-checks (handshake ratios, success counts) (R1)
- paper/analysis_slow_samples.py — slow-sample audit (R1)
- paper/analysis_success_curve_bootstrap.py — P(first token within t) + block bootstrap (R1)
- paper/analysis_tail_timeseries.py — hourly p90 / >10s fraction timeseries (R1)
- paper/analysis_quota_forensics2.py — quota forensics, per-day 429 counts, co-consumer alignment (R2)
- paper/analysis_blockperm.py — block permutation test (Fisher -> p=0.3608) (R2)
- paper/analysis_typo_checks.py — typo/schema consistency checks (R2)
- paper/analysis_round3.py — round-3 numbers (per-day outcome table, 5xx incident, KM) (R3)
- paper/round3_numbers.md — round-3 number dump (R3)
- paper/gen_figs_rev.py — figure generation (R1 revision)
- paper/gen_figs_quota2.py — quota figure generation (R2)
- paper/fig_numbers*.json — figure-number sidecars (script outputs)
- paper/revision_results_ledger.md — full script-output ledger (R1-R3)
- paper/changed_numbers.md — paper-value -> script-line traceability (R1-R3)
- paper/response_to_reviewers.md — point-by-point reviewer responses (R1-R3)
- README.md — what this is + how to reproduce
- LICENSE — TO DECIDE (proposal: MIT for code, CC-BY-4.0 for data/snapshot)

## EXCLUDE from public repo
- data/probe.jsonl — LIVE log, keeps growing; post-freeze rows must not mix in
- data/probe_stderr.log — empty runtime log
- __pycache__/ — bytecode
- probe.py.bak20260927 / probe.py.bak20260927b — local backups
- abstract_draft_*.md — intermediate drafts (v5 = registered abstract, kept locally only)
- stats_20260927.* / verification_20260927.md — superseded by 20260929 versions
- paper/gen_figs.py — old figure script, superseded by gen_figs_rev.py
- paper/writer_brief.md / paper/writer_brief_round2.md — internal working briefs
- paper/analysis_slow_samples_output.txt — intermediate stdout, superseded by ledger
- paper/*.aux, *.bbl, *.blg, *.log, *.out, __pycache__ — build artifacts
- paper/*.cls, *.sty, *.bst, xstring.tex — vendored TeX classes (standard TeX Live has them)

## Zenodo plan (after user confirms the above + license)
- Record A (dataset + software): snapshot + probe.py + analysis scripts -> DOI_A
- Record B (publication/preprint): revised paper.pdf -> DOI_B
- Link A <-> B as related identifiers; then fill [REPO_URL]/[ZENODO_DOI] in
  paper.tex Data Availability, recompile, hand final PDF to user for approval,
  and re-upload to HotCRP #286 (still replaceable until 10/9 23:59 AoE).
