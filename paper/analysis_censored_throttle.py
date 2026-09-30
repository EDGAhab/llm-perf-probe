#!/usr/bin/env python3
"""
Task A3: censored throttling re-analysis (SIGMETRICS 2027 Major Revision).

Re-analysis of provider throttling treating http_429/timeout as censoring:
- bad = slow or rejected, evaluated over ALL requests (not only successes),
  so the admission-control coupling alternative (reject-instead-of-queue)
  cannot mechanically depress the comparison.

Frozen snapshot: data/snapshot_20260929.jsonl (READ-ONLY).

Wilson 95% CI (score interval, z=1.96):
    Given k "events" out of n trials, p_hat = k/n,
    denom = 1 + z^2/n,
    center = (p_hat + z^2/(2n)) / denom,
    half   = z * sqrt(p_hat*(1-p_hat)/n + z^2/(4n^2)) / denom,
    CI     = (center - half, center + half).
"""

import json
import os
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT = os.path.join(os.path.dirname(HERE), "data", "snapshot_20260929.jsonl")
PDT = timedelta(hours=-7)
Z = 1.96

SLOW_MS = 10000  # ttft threshold for "slow"
REJECTED_ERRORS = ("http_429", "timeout")


def wilson(k, n, z=Z):
    if n == 0:
        return (0.0, float("nan"), float("nan"))
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * ((p * (1.0 - p) / n + z * z / (4.0 * n * n)) ** 0.5) / denom
    return (p, max(0.0, center - half), min(1.0, center + half))


def fmt_pct(k, n):
    p, lo, hi = wilson(k, n)
    return "%d/%d=%.1f%% [%.1f%%, %.1f%%]" % (k, n, 100 * p, 100 * lo, 100 * hi)


def pdt_hour_of(ts):
    dt = datetime.fromtimestamp(ts, tz=timezone.utc) + PDT
    return dt.hour


def load(provider):
    rows = []
    for line in open(SNAPSHOT):
        r = json.loads(line)
        if r["provider"] != provider:
            continue
        err = r["error"]
        ttft = r["ttft_ms"]
        success = (err is None and ttft is not None)
        slow = success and ttft > SLOW_MS
        rejected = err in REJECTED_ERRORS
        rows.append({
            "hour": pdt_hour_of(r["ts"]),
            "success": success,
            "slow": slow,
            "rejected": rejected,
            "bad": slow or rejected,
        })
    return rows


def in_night(hour):
    return 0 <= hour < 10


def main():
    gemini = load("gemini")
    groq = load("groq")
    print("gemini rows:", len(gemini), " groq rows:", len(groq))

    # --- data-quality checks ---
    n_err_null_ttft_null_gemini = sum(1 for r in gemini)  # computed properly below
    n_err_null_ttft_null_gemini = 0
    for line in open(SNAPSHOT):
        r = json.loads(line)
        if r["provider"] == "gemini" and r["error"] is None and r["ttft_ms"] is None:
            n_err_null_ttft_null_gemini += 1
    n_timeout_gemini = sum(1 for r in gemini if r["rejected"] and True)
    n_timeout_exact = 0
    for line in open(SNAPSHOT):
        r = json.loads(line)
        if r["provider"] == "gemini" and r["error"] == "timeout":
            n_timeout_exact += 1
    print("CHECK gemini error==None & ttft_ms==None rows:", n_err_null_ttft_null_gemini)
    print("CHECK gemini error=='timeout' rows:", n_timeout_exact)
    distinct_errs = set()
    for line in open(SNAPSHOT):
        r = json.loads(line)
        if r["provider"] == "gemini":
            distinct_errs.add(r["error"])
    print("CHECK distinct gemini error strings:", sorted(map(str, distinct_errs)))

    # --- (1-3) gemini NIGHT vs DAY ---
    for label, rows in (("NIGHT 00-09 PDT", [r for r in gemini if in_night(r["hour"])]),
                        ("DAY 10-23 PDT",   [r for r in gemini if not in_night(r["hour"])])):
        n_all = len(rows)
        n_succ = sum(1 for r in rows if r["success"])
        n_bad = sum(1 for r in rows if r["bad"])
        n_slow = sum(1 for r in rows if r["slow"])
        n_rej = sum(1 for r in rows if r["rejected"])
        print("GEMINI %s:" % label)
        print("  n_all=%d n_success=%d" % (n_all, n_succ))
        print("  (1) P(bad|all)    =", fmt_pct(n_bad, n_all))
        print("  (2) P(slow|succ)  =", fmt_pct(n_slow, n_succ))
        print("  (3) P(rej|all)    =", fmt_pct(n_rej, n_all))

    # --- (4) hourly 429-rate table for gemini (PDT 0-23) ---
    print("HOURLY gemini 429-rate table (PDT):")
    print("hour n_all n_429 rate")
    hourly = []
    for h in range(24):
        hr = [r for r in gemini if r["hour"] == h]
        n_all = len(hr)
        n_429 = 0
        for line in open(SNAPSHOT):
            r = json.loads(line)
            if (r["provider"] == "gemini" and r["error"] == "http_429"
                    and pdt_hour_of(r["ts"]) == h):
                n_429 += 1
        rate = n_429 / n_all if n_all else 0.0
        hourly.append((h, n_all, n_429, rate))
        print("%2d %6d %6d %6.1f%%" % (h, n_all, n_429, 100 * rate))
    gt50 = [h for h, n, k, rt in hourly if rt > 0.50]
    eq0 = [h for h, n, k, rt in hourly if rt == 0.0]
    print("hours with 429-rate >50%%:", gt50)
    print("hours with 429-rate ==0%%:", eq0)

    # --- (5) OLD comparison recomputed: throttled hours = rate>50% ---
    throttled = set(gt50)
    inside = [r for r in gemini if r["hour"] in throttled]
    outside = [r for r in gemini if r["hour"] not in throttled]
    nsi = sum(1 for r in inside if r["success"]); nsl_i = sum(1 for r in inside if r["slow"])
    nso = sum(1 for r in outside if r["success"]); nsl_o = sum(1 for r in outside if r["slow"])
    print("OLD-COMPARISON throttled hours (429-rate>50%%):", sorted(throttled))
    print("  inside throttled: slow|success =", fmt_pct(nsl_i, nsi))
    print("  outside throttled: slow|success =", fmt_pct(nsl_o, nso))

    # --- (6) groq contrast, DAY vs NIGHT ---
    for label, rows in (("NIGHT 00-09 PDT", [r for r in groq if in_night(r["hour"])]),
                        ("DAY 10-23 PDT",   [r for r in groq if not in_night(r["hour"])])):
        n_all = len(rows)
        n_succ = sum(1 for r in rows if r["success"])
        n_bad = sum(1 for r in rows if r["bad"])
        n_slow = sum(1 for r in rows if r["slow"])
        n_rej = sum(1 for r in rows if r["rejected"])
        print("GROQ %s:" % label)
        print("  n_all=%d n_success=%d" % (n_all, n_succ))
        print("  (1) P(bad|all)    =", fmt_pct(n_bad, n_all))
        print("  (2) P(slow|succ)  =", fmt_pct(n_slow, n_succ))
        print("  (3) P(rej|all)    =", fmt_pct(n_rej, n_all))


if __name__ == "__main__":
    main()
