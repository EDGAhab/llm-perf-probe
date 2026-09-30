#!/usr/bin/env python3
"""A6+A7 for SIGMETRICS 2027 major revision: tail time series + hourly tail structure.

Reads the FROZEN snapshot ~/workspace/llm-perf-probe/data/snapshot_20260929.jsonl (read-only).
Every number printed below comes from this script's own computation.

A6: gemini successful rows -> 12h bins anchored at snapshot start + schema split (OLD vs NEW).
A7: gemini successful rows -> PDT hour-of-day groups: n, median, p90, slow fraction + Wilson 95% CI.

Writes: ~/workspace/llm-perf-probe/paper/fig_numbers_hourly_tail.json
"""
import json, math
from datetime import datetime, timezone, timedelta
from collections import defaultdict

SNAP = "/home/hatch/workspace/llm-perf-probe/data/snapshot_20260929.jsonl"
OUT = "/home/hatch/workspace/llm-perf-probe/paper/fig_numbers_hourly_tail.json"
Z = 1.96  # 95%
PDT = timedelta(hours=-7)

def wilson(k, n, z=Z):
    """Wilson score interval for k successes in n trials."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1.0 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = (z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))

def percentile(sorted_vals, q):
    """Linear-interpolation percentile, same convention as numpy.percentile default."""
    n = len(sorted_vals)
    if n == 0:
        return float("nan")
    if n == 1:
        return float(sorted_vals[0])
    pos = (n - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return float(sorted_vals[int(pos)])
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo))

rows = []
with open(SNAP) as f:
    for line in f:
        line = line.strip()
        if line:
            rows.append(json.loads(line))
print(f"TOTAL ROWS READ: {len(rows)}")

# success = error is None and ttft_ms is not None
anom_err_null_ttft_null = sum(1 for r in rows if r.get("error") is None and r.get("ttft_ms") is None)
anom_err_set_ttft_set = sum(1 for r in rows if r.get("error") is not None and r.get("ttft_ms") is not None)
print(f"ANOMALY check: error=None but ttft_ms=None: {anom_err_null_ttft_null}")
print(f"ANOMALY check: error set but ttft_ms set: {anom_err_set_ttft_set}")
assert anom_err_null_ttft_null == 0 and anom_err_set_ttft_set == 0, "schema assumption violated"

gem_all = [r for r in rows if r.get("provider") == "gemini"]
gem_succ = [r for r in gem_all if r.get("error") is None and r.get("ttft_ms") is not None]
print(f"GEMINI rows total: {len(gem_all)}, successful: {len(gem_succ)}")
print(f"GEMINI failed rows: {len(gem_all) - len(gem_succ)}")

# schema split: NEW = 'dns_ms' key present, OLD = absent
old = [r for r in gem_succ if "dns_ms" not in r]
new = [r for r in gem_succ if "dns_ms" in r]
trans_only = [r for r in gem_succ if "dns_ms" not in r and "error_body" in r]
print(f"SCHEMA split among successful gemini: OLD(no dns_ms)={len(old)}, NEW(dns_ms present)={len(new)}")
print(f"  transition rows (error_body only, counted in OLD): {len(trans_only)}")
assert len(old) + len(new) == len(gem_succ)

SLOW_T = 10000.0

# ---------------- A6: 12h bins anchored at snapshot start ----------------
anchor = datetime(2026, 9, 25, 3, 50, 0, tzinfo=timezone.utc)  # 2026-09-25 03:50 UTC
BIN = 12 * 3600
first_ts = min(r["ts"] for r in rows)
last_ts = max(r["ts"] for r in rows)
print(f"SNAPSHOT span UTC: {datetime.fromtimestamp(first_ts, timezone.utc).isoformat()} .. "
      f"{datetime.fromtimestamp(last_ts, timezone.utc).isoformat()}")
print(f"BIN anchor: {anchor.isoformat()} (12h windows)")

nbins = math.ceil((last_ts - anchor.timestamp()) / BIN)
bin_rows = defaultdict(list)
for r in gem_succ:
    b = int((r["ts"] - anchor.timestamp()) // BIN)
    bin_rows[b].append(r)

print("\n=== A6: 12h-bin slow-rate time series (gemini, successful only, slow = ttft_ms > 10000) ===")
print(f"{'bin':>3} | {'start_UTC':>20} | {'start_PDT':>20} | {'n_succ':>7} | {'n_slow':>7} | {'slow_rate':>9} | {'Wilson95%CI':>26}")
series = []
for b in range(nbins):
    bs = anchor + timedelta(seconds=b * BIN)
    bs_pdt = bs + PDT
    rs = bin_rows.get(b, [])
    n = len(rs)
    ns = sum(1 for r in rs if r["ttft_ms"] > SLOW_T)
    rate = ns / n if n else float("nan")
    lo, hi = wilson(ns, n)
    print(f"{b:>3} | {bs.strftime('%Y-%m-%d %H:%M UTC'):>20} | "
          f"{bs_pdt.strftime('%Y-%m-%d %H:%M PDT'):>20} | {n:>7} | {ns:>7} | {rate*100:>8.2f}% | "
          f"[{lo*100:5.2f}%, {hi*100:5.2f}%]")
    series.append({"bin": b, "bin_start_utc": bs.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "n": n, "slow_frac": rate, "ci_lo": lo, "ci_hi": hi})

# ---------------- A6 schema split ----------------
print("\n=== A6: schema split (gemini successful rows) ===")
for name, grp in [("OLD (no dns_ms)", old), ("NEW (dns_ms present)", new)]:
    n = len(grp)
    ns = sum(1 for r in grp if r["ttft_ms"] > SLOW_T)
    rate = ns / n
    lo, hi = wilson(ns, n)
    med = percentile(sorted(r["ttft_ms"] for r in grp), 0.5)
    print(f"{name}: n_success={n}, n_slow={ns}, slow_rate={rate*100:.2f}%, "
          f"Wilson95%CI=[{lo*100:.2f}%, {hi*100:.2f}%], median_ttft_ms={med:.1f}")
    old_start = min(r["ts"] for r in grp); old_end = max(r["ts"] for r in grp)
    print(f"   time span UTC: {datetime.fromtimestamp(old_start, timezone.utc).isoformat()} .. "
          f"{datetime.fromtimestamp(old_end, timezone.utc).isoformat()}")

# ---------------- A7: hourly by PDT ----------------
print("\n=== A7: hourly tail structure (gemini successful, PDT hour) ===")
print(f"{'hr(PDT)':>8} | {'n':>6} | {'median_ms':>10} | {'p90_ms':>10} | {'>10s frac':>10} | {'Wilson95%CI':>26}")
hourly = {}
for h in range(24):
    rs = [r for r in gem_succ if (datetime.fromtimestamp(r["ts"], timezone.utc) + PDT).hour == h]
    n = len(rs)
    vals = sorted(r["ttft_ms"] for r in rs)
    med = percentile(vals, 0.5)
    p90 = percentile(vals, 0.9)
    ns = sum(v > SLOW_T for v in vals)
    frac = ns / n if n else float("nan")
    lo, hi = wilson(ns, n)
    hourly[h] = {"n": n, "median": med, "p90": p90, "slow_frac": frac, "ci_lo": lo, "ci_hi": hi}
    print(f"{h:>8} | {n:>6} | {med:>10.1f} | {p90:>10.1f} | {frac*100:>9.2f}% | "
          f"[{lo*100:5.2f}%, {hi*100:5.2f}%]")

# hours driving the tail: top by slow fraction
print("\nTop 5 hours by >10s fraction:")
for h in sorted(range(24), key=lambda x: -(hourly[x]["slow_frac"] if hourly[x]["n"] else -1))[:5]:
    hd = hourly[h]
    print(f"  hour {h}: n={hd['n']}, median={hd['median']:.1f} ms, p90={hd['p90']:.1f} ms, "
          f"slow_frac={hd['slow_frac']*100:.2f}% [{hd['ci_lo']*100:.2f}%, {hd['ci_hi']*100:.2f}%]")

# ---------------- write fig numbers ----------------
fig = {
    "meta": {
        "source": "snapshot_20260929.jsonl (frozen, 6604 rows)",
        "provider": "gemini", "subset": "successful rows (error is None and ttft_ms is not None)",
        "slow_def_ms": SLOW_T, "ci": "Wilson 95%",
        "bin_anchor_utc": anchor.isoformat(), "bin_hours": 12,
    },
    "hourly_p90_ms": [hourly[h]["p90"] for h in range(24)],
    "hourly_slow_frac": [hourly[h]["slow_frac"] for h in range(24)],
    "hourly_n": [hourly[h]["n"] for h in range(24)],
    "bins_12h": series,
}
with open(OUT, "w") as f:
    json.dump(fig, f, indent=2)
print(f"\nWROTE {OUT}")
