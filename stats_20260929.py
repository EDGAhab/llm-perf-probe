#!/usr/bin/env python3
"""SIGMETRICS 2027 probe stats, frozen snapshot 2026-09-29.

Freezes data/probe.jsonl at runtime (records with ts <= FREEZE_TS) into
data/snapshot_20260929.jsonl, then computes per-provider TTFT/ITL
distributions, reasoning-token contribution (Groq), error rates, 429 hourly
clustering, diurnal (PDT) patterns, connection-phase decomposition
(dns/tcp/tls, new-schema subsample only), and tail analysis.
Writes stats_20260929.md and verification_20260929.md.
Numbers come only from this script; stdlib only.

Usage: python3 stats_20260929.py
"""
import json
import math
import os
import time
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "probe.jsonl")
SNAP = os.path.join(HERE, "data", "snapshot_20260929.jsonl")
OUT = os.path.join(HERE, "stats_20260929.md")
VER = os.path.join(HERE, "verification_20260929.md")
PDT = timezone(timedelta(hours=-7))  # PDT in September


def pct(sorted_vals, q):
    """Linear-interpolation percentile (numpy 'linear' default)."""
    n = len(sorted_vals)
    if n == 0:
        return float("nan")
    if n == 1:
        return sorted_vals[0]
    pos = q / 100.0 * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def std(xs):
    n = len(xs)
    if n < 2:
        return float("nan")
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))


def fmt(x, digits=1):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:.{digits}f}"


def main():
    freeze_ts = time.time()
    rows = []
    with open(DATA) as fh:
        for line in fh:
            line = line.strip()
            if line:
                r = json.loads(line)
                if r["ts"] <= freeze_ts:
                    rows.append(r)
    n_lines = len(rows)
    with open(SNAP, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    ts_first = rows[0]["ts_iso"]
    ts_last = rows[-1]["ts_iso"]
    days = (rows[-1]["ts"] - rows[0]["ts"]) / 86400.0

    provs = ["groq", "gemini", "mistral"]
    ok = {p: [r for r in rows if r["provider"] == p and r.get("error") is None
              and r.get("http_status") == 200 and r.get("ttft_ms") is not None]
          for p in provs}
    # new-schema subsample: has dns/tcp/tls timing (patch landed 2026-09-27)
    newsch = {p: [r for r in ok[p]
                  if r.get("dns_ms") is not None and r.get("tcp_ms") is not None
                  and r.get("tls_ms") is not None]
              for p in provs}

    # ---- 1. TTFT (visible first token) distribution ----
    ttft = {}
    for p in provs:
        xs = sorted(r["ttft_ms"] for r in ok[p])
        ttft[p] = {"n": len(xs), "median": pct(xs, 50), "p90": pct(xs, 90),
                   "p99": pct(xs, 99), "p999": pct(xs, 99.9),
                   "mean": mean(xs), "std": std(xs),
                   "min": xs[0] if xs else float("nan"),
                   "max": xs[-1] if xs else float("nan"),
                   "gt10s": sum(1 for x in xs if x > 10000)}

    # ---- 2. reasoning contribution (ttft_any vs ttft) ----
    reason = {}
    for p in provs:
        gaps = sorted(r["ttft_ms"] - r["ttft_any_ms"] for r in ok[p]
                      if r.get("ttft_any_ms") is not None)
        nr = [r["n_reasoning_chunks"] or 0 for r in ok[p]]
        reason[p] = {"n": len(gaps), "gap_median": pct(gaps, 50),
                     "gap_p90": pct(gaps, 90), "gap_mean": mean(gaps),
                     "n_reason_med": pct(sorted(nr), 50),
                     "n_reason_p90": pct(sorted(nr), 90)}

    # ---- 3. ITL from content chunk arrival times ----
    itl = {}
    nchunks = {}
    for p in provs:
        diffs = []
        ncs = []
        for r in ok[p]:
            ct = r.get("chunk_times_ms") or []
            ncs.append(len(ct))
            for a, b in zip(ct, ct[1:]):
                d = b - a
                if d >= 0:
                    diffs.append(d)
        diffs.sort()
        ncs.sort()
        itl[p] = {"n_itl": len(diffs), "med": pct(diffs, 50),
                  "p90": pct(diffs, 90), "p99": pct(diffs, 99),
                  "mean": mean(diffs)}
        nchunks[p] = {"n": len(ncs), "med": pct(ncs, 50), "p90": pct(ncs, 90),
                      "mean": mean(ncs)}

    # ---- 4. error rates ----
    errcats = ["http_429", "http_5xx", "timeout"]
    err = {}
    for p in provs:
        tot = sum(1 for r in rows if r["provider"] == p)
        err[p] = {"n": tot}
        for e in errcats:
            c = sum(1 for r in rows if r["provider"] == p and r.get("error") == e)
            err[p][e] = (c, 100.0 * c / tot if tot else 0.0)

    # 429 hourly clustering (PDT hour -> 429 rate)
    hourly429 = {p: {} for p in provs}
    for p in provs:
        for h in range(24):
            tot = sum(1 for r in rows if r["provider"] == p
                      and datetime.fromtimestamp(r["ts"], tz=timezone.utc)
                      .astimezone(PDT).hour == h)
            c429 = sum(1 for r in rows if r["provider"] == p
                       and r.get("error") == "http_429"
                       and datetime.fromtimestamp(r["ts"], tz=timezone.utc)
                       .astimezone(PDT).hour == h)
            hourly429[p][h] = (c429, tot, 100.0 * c429 / tot if tot else 0.0)

    # ---- 5. diurnal: hourly median TTFT (PDT) ----
    diurnal = {p: {} for p in provs}
    for p in provs:
        for h in range(24):
            xs = sorted(r["ttft_ms"] for r in ok[p]
                        if datetime.fromtimestamp(r["ts"], tz=timezone.utc)
                        .astimezone(PDT).hour == h)
            diurnal[p][h] = (len(xs), pct(xs, 50) if xs else float("nan"))

    # day vs night split (PDT): day 08-20, night 20-08
    daynight = {}
    for p in provs:
        day = sorted(r["ttft_ms"] for r in ok[p]
                     if 8 <= datetime.fromtimestamp(r["ts"], tz=timezone.utc)
                     .astimezone(PDT).hour < 20)
        night = sorted(r["ttft_ms"] for r in ok[p]
                       if not (8 <= datetime.fromtimestamp(r["ts"], tz=timezone.utc)
                               .astimezone(PDT).hour < 20))
        daynight[p] = {"day_n": len(day), "day_med": pct(day, 50),
                       "night_n": len(night), "night_med": pct(night, 50)}

    # ---- 6. connection-phase decomposition (new-schema subsample) ----
    conn = {}
    for p in provs:
        cs = sorted((r["dns_ms"] + r["tcp_ms"] + r["tls_ms"]) for r in newsch[p])
        ratios = sorted((r["dns_ms"] + r["tcp_ms"] + r["tls_ms"]) / r["ttft_ms"]
                        for r in newsch[p] if r["ttft_ms"] and r["ttft_ms"] > 0)
        conn[p] = {"n": len(cs), "conn_med": pct(cs, 50),
                   "conn_p90": pct(cs, 90), "ratio_med": pct(ratios, 50)}
    # Gemini slow samples: is the tail in connection setup or server time?
    gslow = [r for r in newsch["gemini"] if r["ttft_ms"] > 10000]
    gslow_conn = sorted(r["dns_ms"] + r["tcp_ms"] + r["tls_ms"] for r in gslow)
    gslow_ratio = sorted((r["dns_ms"] + r["tcp_ms"] + r["tls_ms"]) / r["ttft_ms"]
                         for r in gslow)
    gslow_ttft = sorted(r["ttft_ms"] for r in gslow)

    # ---- 7. throttled-hours vs slow samples (gemini) ----
    # throttled hour = PDT hour with 429 rate > 50%
    thro_hours = [h for h in range(24) if hourly429["gemini"][h][2] > 50.0]
    def in_thro(r):
        return datetime.fromtimestamp(r["ts"], tz=timezone.utc) \
            .astimezone(PDT).hour in thro_hours
    g_ok = ok["gemini"]
    slow_in = sum(1 for r in g_ok if r["ttft_ms"] > 10000 and in_thro(r))
    tot_in = sum(1 for r in g_ok if in_thro(r))
    slow_out = sum(1 for r in g_ok if r["ttft_ms"] > 10000 and not in_thro(r))
    tot_out = sum(1 for r in g_ok if not in_thro(r))

    # ---- write stats markdown ----
    L = []
    A = L.append
    A("# SIGMETRICS probe stats — frozen snapshot 2026-09-29\n")
    A(f"- Frozen snapshot: `data/snapshot_20260929.jsonl`, **{n_lines} lines**, "
      f"freeze_ts={freeze_ts:.0f} "
      f"({datetime.fromtimestamp(freeze_ts, tz=timezone.utc).isoformat()}).")
    A(f"- Time range: `{ts_first}` → `{ts_last}` (UTC), {fmt(days, 1)} days.")
    A(f"- Local timezone for diurnal analysis: America/Los_Angeles (PDT, UTC-7).")
    A("- Successful (HTTP 200, no error) samples used for latency stats: "
      + ", ".join(f"{p} {len(ok[p])}" for p in provs) + ".")
    A("- New-schema subsample (dns/tcp/tls timing, patch landed 2026-09-27): "
      + ", ".join(f"{p} {len(newsch[p])}" for p in provs) + ".")
    A("- Percentiles use linear interpolation; std is sample std (n-1).\n")

    A("## 1. TTFT distribution (visible first content token, ms)\n")
    A("| provider | n | median | p90 | p99 | p99.9 | mean | std | max | "
      ">10s (n, %) |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for p in provs:
        t = ttft[p]
        A(f"| {p} | {t['n']} | {fmt(t['median'])} | {fmt(t['p90'])} | "
          f"{fmt(t['p99'])} | {fmt(t['p999'], 0)} | {fmt(t['mean'])} | "
          f"{fmt(t['std'])} | {fmt(t['max'], 0)} | {t['gt10s']}, "
          f"{fmt(100.0 * t['gt10s'] / t['n'] if t['n'] else 0)}% |")
    A("")

    A("## 2. Reasoning-token contribution (ttft_ms − ttft_any_ms, ms)\n")
    A("ttft_any = first token of any kind (incl. reasoning); "
      "ttft = first *visible* content token. Gap = reasoning delay.")
    A("| provider | n | gap median | gap p90 | gap mean | "
      "reasoning chunks median | reasoning chunks p90 |")
    A("|---|---|---|---|---|---|---|")
    for p in provs:
        g = reason[p]
        A(f"| {p} | {g['n']} | {fmt(g['gap_median'])} | {fmt(g['gap_p90'])} | "
          f"{fmt(g['gap_mean'])} | {fmt(g['n_reason_med'], 0)} | "
          f"{fmt(g['n_reason_p90'], 0)} |")
    A("")

    A("## 3. Inter-token latency (ITL, ms) from content-chunk arrival times\n")
    A("| provider | ITL samples | median | p90 | p99 | mean |")
    A("|---|---|---|---|---|---|")
    for p in provs:
        i = itl[p]
        A(f"| {p} | {i['n_itl']} | {fmt(i['med'], 2)} | {fmt(i['p90'], 2)} | "
          f"{fmt(i['p99'], 2)} | {fmt(i['mean'], 2)} |")
    A("")
    A("Content chunks per successful response:")
    A("| provider | n | median chunks | p90 | mean |")
    A("|---|---|---|---|---|")
    for p in provs:
        c = nchunks[p]
        A(f"| {p} | {c['n']} | {fmt(c['med'], 0)} | {fmt(c['p90'], 0)} | "
          f"{fmt(c['mean'], 1)} |")
    A("")

    A("## 4. Error rates\n")
    A("| provider | n total | 429 (n, %) | 5xx (n, %) | timeout (n, %) | "
      "success (n, %) |")
    A("|---|---|---|---|---|---|")
    for p in provs:
        e = err[p]
        s = e["n"] - sum(e[c][0] for c in errcats)
        A(f"| {p} | {e['n']} | {e['http_429'][0]}, {fmt(e['http_429'][1])}% | "
          f"{e['http_5xx'][0]}, {fmt(e['http_5xx'][1])}% | "
          f"{e['timeout'][0]}, {fmt(e['timeout'][1])}% | "
          f"{s}, {fmt(100.0 * s / e['n'])}% |")
    A("")
    A("429 rate by hour of day (PDT), per provider (count/total per hour):")
    A("| hour (PDT) | groq | gemini | mistral |")
    A("|---|---|---|---|")
    for h in range(24):
        cells = []
        for p in provs:
            c429, tot, rate = hourly429[p][h]
            cells.append(f"{c429}/{tot} ({fmt(rate, 0)}%)")
        A(f"| {h:02d} | " + " | ".join(cells) + " |")
    A("")

    A("## 5. Diurnal pattern: hourly median TTFT in ms (PDT)\n")
    A("n = successful samples in that hour.")
    A("| hour (PDT) | groq (n, med) | gemini (n, med) | mistral (n, med) |")
    A("|---|---|---|---|")
    for h in range(24):
        cells = []
        for p in provs:
            n, m = diurnal[p][h]
            cells.append(f"{n}, {fmt(m, 0)}")
        A(f"| {h:02d} | " + " | ".join(cells) + " |")
    A("")
    A("Day (08:00–20:00 PDT) vs night median TTFT (ms):")
    A("| provider | day n | day median | night n | night median | "
      "day−night diff |")
    A("|---|---|---|---|---|---|")
    for p in provs:
        d = daynight[p]
        diff = d["day_med"] - d["night_med"]
        A(f"| {p} | {d['day_n']} | {fmt(d['day_med'])} | {d['night_n']} | "
          f"{fmt(d['night_med'])} | {fmt(diff, 0)} |")
    A("")

    A("## 6. Connection-phase decomposition (new-schema subsample only)\n")
    A("conn_setup = dns_ms + tcp_ms + tls_ms. "
      "Instrumentation landed 2026-09-27; pre-patch samples excluded here.")
    A("| provider | n | conn_setup median (ms) | conn_setup p90 (ms) | "
      "conn/TTFT median share |")
    A("|---|---|---|---|---|")
    for p in provs:
        c = conn[p]
        A(f"| {p} | {c['n']} | {fmt(c['conn_med'])} | {fmt(c['conn_p90'])} | "
          f"{fmt(100.0 * c['ratio_med'])}% |")
    A("")
    A(f"Gemini slow samples (TTFT > 10 s) within new-schema subsample: "
      f"n={len(gslow)}.")
    A(f"- slow-sample TTFT: median {fmt(pct(gslow_ttft, 50), 0)} ms, "
      f"max {fmt(pct(gslow_ttft, 100), 0)} ms.")
    A(f"- slow-sample conn_setup: median {fmt(pct(gslow_conn, 50), 0)} ms.")
    A(f"- conn_setup share of TTFT on slow samples: median "
      f"{fmt(100.0 * pct(gslow_ratio, 50), 1)}%.")
    A("- Reading: a small conn share on slow samples places the tail "
      "server-side, not in connection setup.\n")

    A("## 7. Throttled hours vs slow samples (Gemini)\n")
    A(f"- Throttled PDT hours (429 rate > 50%): "
      f"{thro_hours if thro_hours else 'none'}.")
    A(f"- Slow (>10 s) share inside throttled hours: {slow_in}/{tot_in} "
      f"= {fmt(100.0 * slow_in / tot_in if tot_in else 0)}%.")
    A(f"- Slow (>10 s) share outside throttled hours: {slow_out}/{tot_out} "
      f"= {fmt(100.0 * slow_out / tot_out if tot_out else 0)}%.")
    A("")

    A("## 8. Cross-provider comparison (medians)\n")
    A("| metric | groq (gpt-oss-20b) | gemini (flash-lite) | "
      "mistral (ministral-3b) |")
    A("|---|---|---|---|")
    t, g, i, c = ttft, reason, itl, nchunks
    A(f"| TTFT median (ms) | {fmt(t['groq']['median'])} | "
      f"{fmt(t['gemini']['median'])} | {fmt(t['mistral']['median'])} |")
    A(f"| TTFT p99 (ms) | {fmt(t['groq']['p99'], 0)} | "
      f"{fmt(t['gemini']['p99'], 0)} | {fmt(t['mistral']['p99'], 0)} |")
    A(f"| TTFT >10s share | {fmt(100.0 * t['groq']['gt10s'] / t['groq']['n'] if t['groq']['n'] else 0)}% | "
      f"{fmt(100.0 * t['gemini']['gt10s'] / t['gemini']['n'] if t['gemini']['n'] else 0)}% | "
      f"{fmt(100.0 * t['mistral']['gt10s'] / t['mistral']['n'] if t['mistral']['n'] else 0)}% |")
    A(f"| reasoning gap median (ms) | {fmt(g['groq']['gap_median'])} | "
      f"{fmt(g['gemini']['gap_median'])} | {fmt(g['mistral']['gap_median'])} |")
    A(f"| ITL median (ms) | {fmt(i['groq']['med'], 2)} | "
      f"{fmt(i['gemini']['med'], 2)} | {fmt(i['mistral']['med'], 2)} |")
    A(f"| content chunks median | {fmt(c['groq']['med'], 0)} | "
      f"{fmt(c['gemini']['med'], 0)} | {fmt(c['mistral']['med'], 0)} |")
    e = err
    A(f"| 429 rate | {fmt(e['groq']['http_429'][1])}% | "
      f"{fmt(e['gemini']['http_429'][1])}% | {fmt(e['mistral']['http_429'][1])}% |")
    A(f"| success rate | "
      f"{fmt(100.0 * (e['groq']['n'] - sum(e['groq'][x][0] for x in errcats)) / e['groq']['n'])}% | "
      f"{fmt(100.0 * (e['gemini']['n'] - sum(e['gemini'][x][0] for x in errcats)) / e['gemini']['n'])}% | "
      f"{fmt(100.0 * (e['mistral']['n'] - sum(e['mistral'][x][0] for x in errcats)) / e['mistral']['n'])}% |")
    A("")

    A("## Limitations affecting this snapshot (from DESIGN.md)\n")
    A("1. **Free tier only**: numbers describe the free-tier client experience; "
      "no extrapolation to paid tiers.")
    A("2. **Single-region client** (US West Coast): latency includes a fixed "
      "network baseline; cross-region conclusions need separate measurement.")
    A("3. **Fixed small models** (gpt-oss-20b, gemini-flash-lite-latest, "
      "ministral-3b-latest): results need not transfer to flagship models.")
    A("4. **429 gaps are non-random** (clustered in quota-exhaustion windows): "
      "diurnal latency curves are computed on successful samples only and "
      "may be biased by missingness; see §4 hourly table.")
    A("5. **Client-clock timing** includes TLS/DNS overhead; §6 decomposes "
      "connection setup on the post-2026-09-27 subsample.")
    A(f"6. **{fmt(days, 1)} days of data**: diurnal/weekly patterns remain "
      "preliminary; the design targets 14 days / 4000+ samples per provider.")
    A("7. **Schema change mid-window**: dns/tcp/tls and error-body capture "
      "landed 2026-09-27; §6 uses only the new-schema subsample.")
    A("")

    with open(OUT, "w") as fh:
        fh.write("\n".join(L))
    print(f"wrote {OUT} ({n_lines} input lines)")

    # ---- verification ----
    V = []
    B = V.append
    B("# Verification — frozen snapshot 2026-09-29\n")
    B(f"- Snapshot file: `data/snapshot_20260929.jsonl` ({n_lines} lines); "
      f"regenerating the stats from the snapshot file must reproduce "
      f"`stats_20260929.md` exactly.")
    per = {}
    for r in rows:
        per[r["provider"]] = per.get(r["provider"], 0) + 1
    B(f"- Per-provider record counts: {per}.")
    ts_sorted = all(rows[i]["ts"] <= rows[i + 1]["ts"]
                    for i in range(len(rows) - 1))
    B(f"- Timestamps non-decreasing in file order: {ts_sorted}.")
    seen = set()
    dups = 0
    for r in rows:
        k = (r["provider"], r["ts"])
        if k in seen:
            dups += 1
        seen.add(k)
    B(f"- Duplicate (provider, ts) pairs: {dups}.")
    n_new = sum(1 for r in rows if r.get("dns_ms") is not None)
    B(f"- Records with dns/tcp/tls timing: {n_new} "
      f"({fmt(100.0 * n_new / n_lines)}%).")
    bad_ttft = sum(1 for p in provs for r in ok[p]
                   if r["ttft_ms"] is None or r["ttft_ms"] < 0)
    B(f"- Successful samples with missing/negative ttft_ms: {bad_ttft}.")
    neg_gap = sum(1 for p in provs for r in ok[p]
                  if r.get("ttft_any_ms") is not None
                  and r["ttft_ms"] < r["ttft_any_ms"])
    B(f"- Successful samples with ttft_ms < ttft_any_ms: {neg_gap} "
      f"(reasoning gap cannot be negative; >0 would flag a timing bug).")
    B(f"- Freeze boundary: all records satisfy ts <= {freeze_ts:.0f}; "
      f"no records from after the freeze are included.")
    B("")
    with open(VER, "w") as fh:
        fh.write("\n".join(V))
    print(f"wrote {VER}")


if __name__ == "__main__":
    main()
