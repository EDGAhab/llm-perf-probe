#!/usr/bin/env python3
"""A8 + A9: all-request success curves + block-bootstrap CIs for the
SIGMETRICS 2027 major revision (llm-perf-probe).

Reads the FROZEN snapshot ~/workspace/llm-perf-probe/data/snapshot_20260929.jsonl
(read-only: this script never writes to it).

Outputs:
  - prints the full RESULTS block (every number quoted below is printed here)
  - ~/workspace/llm-perf-probe/paper/fig_numbers_success_curve.json
    (per-provider {t_grid_s, prob} for the new success-curve figure)

Definitions:
  - success := error is None AND ttft_ms is not None
  - success-curve: over ALL rows of a provider; rows with no first visible
    token (429s, timeouts, 5xx, ...) count as never receiving a token.
  - block bootstrap: 3-hour blocks on ts, resampled with replacement,
    fixed seed, 2000 replicates; 95% percentile CIs.
"""

import json
import os
import numpy as np

SNAP = os.path.expanduser("~/workspace/llm-perf-probe/data/snapshot_20260929.jsonl")
PAPER_DIR = os.path.expanduser("~/workspace/llm-perf-probe/paper")
FIG_JSON = os.path.join(PAPER_DIR, "fig_numbers_success_curve.json")

T_GRID_S = [0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 7.5, 10, 15, 20, 30, 60]
BLOCK_S = 3 * 3600          # 3-hour blocks
N_REP = 2000
SEED = 20260929

rows = [json.loads(l) for l in open(SNAP)]
assert len(rows) == 6604, len(rows)

# ---- success definition verification -------------------------------------
# success := error is None and ttft_ms is not None
# Verify the two halves always agree (so there are no edge cases either way).
weird = [r for r in rows if (r["error"] is None) != (r["ttft_ms"] is not None)]
print("SUCCESS-DEFINITION CHECK:")
print(f"  n_rows={len(rows)} n_success={sum(1 for r in rows if r['error'] is None and r['ttft_ms'] is not None)} "
      f"n_failed={sum(1 for r in rows if r['error'] is not None)} "
      f"n_rows_where_(error is None)!=(ttft_ms not None)={len(weird)}")
print()

providers = sorted({r["provider"] for r in rows})
assert providers == ["gemini", "groq", "mistral"], providers

for r in rows:
    r["ok"] = (r["error"] is None and r["ttft_ms"] is not None)

byprov = {p: [r for r in rows if r["provider"] == p] for p in providers}

# ---- A8: success curves over ALL requests --------------------------------
print("A8 — SUCCESS CURVES OVER ALL REQUESTS")
print("P(first visible token within t s) = fraction of ALL rows with ttft_ms <= t*1000")
print("(429s/timeouts/5xx count as never receiving a token)")
fig = {}
for p in providers:
    R = byprov[p]
    n = len(R)
    probs = [sum(1 for r in R if r["ttft_ms"] is not None and r["ttft_ms"] <= t * 1000) / n
             for t in T_GRID_S]
    fig[p] = {"t_grid_s": T_GRID_S, "prob": probs}
    line = "  %-8s n_all=%4d n_ok=%4d : " % (p, n, sum(r["ok"] for r in R))
    line += " ".join(f"{t}:{q:.4f}" for t, q in zip(T_GRID_S, probs))
    print(line)
print()
print("A8 — KEY POINTS:")
for p in providers:
    probs = fig[p]["prob"]
    i2, i3, i10 = T_GRID_S.index(2), T_GRID_S.index(3), T_GRID_S.index(10)
    print(f"  {p}: P(<=2s)={probs[i2]:.4f}  P(<=3s)={probs[i3]:.4f}  P(<=10s)={probs[i10]:.4f}")
print()
# gemini slow shares among successful rows (honest SLO numbers)
g_ok = [r for r in byprov["gemini"] if r["ok"]]
ng = len(g_ok)
sh2 = sum(1 for r in g_ok if r["ttft_ms"] > 2000) / ng
sh3 = sum(1 for r in g_ok if r["ttft_ms"] > 3000) / ng
print("GEMINI HONEST-SLO NUMBERS (among successful gemini rows):")
print(f"  n_gemini_success={ng}")
print(f"  share with ttft_ms > 2000 ms = {sh2:.4f}")
print(f"  share with ttft_ms > 3000 ms = {sh3:.4f}")
print()

os.makedirs(PAPER_DIR, exist_ok=True)
with open(FIG_JSON, "w") as f:
    json.dump(fig, f, indent=2)
print(f"wrote {FIG_JSON}")

# ---- A9: block bootstrap 95% CIs ------------------------------------------
print()
print("A9 — BLOCK BOOTSTRAP 95% CIs")
print(f"  block length: 3 h (by ts); replicates: {N_REP}; seed: {SEED}")

t0 = min(r["ts"] for r in rows)
block_id = [int((r["ts"] - t0) // BLOCK_S) for r in rows]
n_blocks = max(block_id) + 1
for i, r in enumerate(rows):
    r["blk"] = block_id[i]
print(f"  timeline blocks: {n_blocks} (span {(max(r['ts'] for r in rows)-t0)/3600:.2f} h)")

ok_byprov = {p: [r for r in byprov[p] if r["ok"]] for p in providers}
groq_gaps_all = np.array([r["ttft_ms"] - r["ttft_any_ms"]
                          for r in ok_byprov["groq"] if r["ttft_any_ms"] is not None])
assert len(groq_gaps_all) == len(ok_byprov["groq"])

def stats_for(row_subset):
    """Compute the A9 statistics on a resampled row list."""
    out = {}
    for p in providers:
        vals = np.array([r["ttft_ms"] for r in row_subset if r["provider"] == p and r["ok"]])
        out[(p, "median_ttft_ms")] = np.median(vals) if len(vals) else np.nan
        out[(p, "p99_ttft_ms")] = np.percentile(vals, 99) if len(vals) else np.nan
    g = np.array([r["ttft_ms"] for r in row_subset if r["provider"] == "gemini" and r["ok"]])
    out[("gemini", "slow_frac_10s")] = (g > 10000).mean() if len(g) else np.nan
    gg = np.array([r["ttft_ms"] - r["ttft_any_ms"]
                   for r in row_subset
                   if r["provider"] == "groq" and r["ok"] and r["ttft_any_ms"] is not None])
    out[("groq", "reason_gap_median_ms")] = np.median(gg) if len(gg) else np.nan
    return out

STAT_KEYS = [
    ("gemini", "median_ttft_ms"), ("groq", "median_ttft_ms"), ("mistral", "median_ttft_ms"),
    ("gemini", "p99_ttft_ms"), ("groq", "p99_ttft_ms"), ("mistral", "p99_ttft_ms"),
    ("gemini", "slow_frac_10s"),
    ("groq", "reason_gap_median_ms"),
]
LABELS = {
    ("gemini", "median_ttft_ms"): "gemini median ttft_ms (successful rows)",
    ("groq", "median_ttft_ms"): "groq median ttft_ms (successful rows)",
    ("mistral", "median_ttft_ms"): "mistral median ttft_ms (successful rows)",
    ("gemini", "p99_ttft_ms"): "gemini p99 ttft_ms (successful rows)",
    ("groq", "p99_ttft_ms"): "groq p99 ttft_ms (successful rows)",
    ("mistral", "p99_ttft_ms"): "mistral p99 ttft_ms (successful rows)",
    ("gemini", "slow_frac_10s"): "gemini slow fraction P(ttft_ms>10000|success)",
    ("groq", "reason_gap_median_ms"): "groq reasoning-gap median (ttft_ms-ttft_any_ms)",
}

point = stats_for(rows)
rng = np.random.default_rng(SEED)
boot = {k: np.empty(N_REP) for k in STAT_KEYS}
blocks_rows = [[] for _ in range(n_blocks)]
for r in rows:
    blocks_rows[r["blk"]].append(r)
for b in range(N_REP):
    sel = rng.integers(0, n_blocks, n_blocks)          # resample blocks w/ replacement
    sample = [r for i in sel for r in blocks_rows[int(i)]]
    s = stats_for(sample)
    for k in STAT_KEYS:
        boot[k][b] = s[k]

print("  point estimates with 95% percentile CIs (block bootstrap):")
for k in STAT_KEYS:
    lo, hi = np.percentile(boot[k], [2.5, 97.5])
    if k[1] == "slow_frac_10s":
        print(f"  {LABELS[k]}: point={point[k]:.4f}  CI=[{lo:.4f},{hi:.4f}]")
    else:
        print(f"  {LABELS[k]}: point={point[k]:.1f} ms  CI=[{lo:.1f},{hi:.1f}] ms")

# ---- CLUSTERING CHECK: gemini slow samples in time -----------------------
print()
print("CLUSTERING CHECK — gemini slow samples (ttft_ms > 10000) across 3h blocks:")
slow_per_block = [sum(1 for r in blocks_rows[b] if r["provider"] == "gemini" and r["ok"] and r["ttft_ms"] > 10000)
                  for b in range(n_blocks)]
total_slow = sum(slow_per_block)
mean = np.mean(slow_per_block)
var = np.var(slow_per_block, ddof=1)
vmr = var / mean
top3 = sorted(slow_per_block, reverse=True)[:3]
top3_share = sum(top3) / total_slow
print(f"  total gemini slow samples (ttft>10s, successful rows): {total_slow}")
print(f"  per-block counts (37 blocks): {slow_per_block}")
print(f"  per-block mean={mean:.4f} var={var:.4f} variance-to-mean ratio={vmr:.4f}")
print(f"  top-3 blocks: counts={top3}, share of all slow samples={top3_share:.4f}")
print()
