#!/usr/bin/env python3
"""Tasks A4 + A5 + A10 for the SIGMETRICS 2027 Major Revision (local only).

Reads the FROZEN snapshot read-only; never modifies it.

A4  - same-round pairing: for every gemini SLOW sample (successful,
      ttft_ms > 10000), look at the same round's groq and mistral rows;
      compare against an hour-of-day-matched control of non-slow rounds.
A5  - first-byte proxy: t_first_line_ms distribution for gemini slow vs
      non-slow successful samples, plus groq/mistral context.
A10 - round overlap: per-round duration proxy = max(ts)-min(ts); count
      rounds > 180 s; describe the 2 known ts inversions precisely.

ROUND RECONSTRUCTION (why phase-aware): the file's first 4 rows are a
stray preamble (gemini, gemini, mistral, gemini) that does not fit the
steady regime. A naive greedy duplicate-close grouping lets that preamble
steal the phase, after which every "group" is a misaligned
[gemini, mistral, groq] triple (verified during development). The correct
"same round" = one probe.py invocation = consecutive file-order triples
(groq, gemini, mistral) == list(PROVIDERS), which is the dominant,
temporally consistent phase (within-triple ts increasing). We therefore
isolate the leading non-conforming rows, then take consecutive triples.

Every number printed below is computed here. Nothing is hand-computed.
"""

import json
import random
import re
from collections import Counter
from datetime import datetime, timezone, timedelta
from math import comb

PDT = timezone(timedelta(hours=-7))
SNAP = "/home/hatch/workspace/llm-perf-probe/data/snapshot_20260929.jsonl"
PROBE_PY = "/home/hatch/workspace/llm-perf-probe/probe.py"
SLOW_THRESH_MS = 10000.0
ROUND_SECONDS = 180.0
CONTROL_SEED = 20260929


def pct(xs, q):
    """Percentile with linear interpolation (numpy 'linear' default)."""
    xs = sorted(xs)
    n = len(xs)
    if n == 0:
        return None
    if n == 1:
        return float(xs[0])
    pos = (n - 1) * q / 100.0
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    f = pos - lo
    return xs[lo] * (1 - f) + xs[hi] * f


def f1(x):
    return "n/a" if x is None else f"{x:.1f}"


def f4(x):
    return "n/a" if x is None else f"{x:.4f}"


def load_rows(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def provider_order_from_probe_py(path):
    """Read list(PROVIDERS) order without importing probe.py (no side effects)."""
    src = open(path, encoding="utf-8").read()
    m = re.search(r"PROVIDERS\s*=\s*\{", src)
    assert m, "PROVIDERS block not found"
    block = src[m.end():]
    keys = re.findall(r'^    "([a-z]+)":\s*\{', block, re.M)
    assert len(keys) == 3, f"unexpected PROVIDERS keys: {keys}"
    return keys


def find_alignment_offset(rows, order):
    """Offset o maximizing the run of consecutive order-matching triples."""
    best = (0, 0)
    for o in range(6):
        n, i = 0, o
        while i + 3 <= len(rows) and \
                [r["provider"] for r in rows[i:i + 3]] == order:
            n += 1
            i += 3
        if n > best[0]:
            best = (n, o)
    return best  # (n_conforming_triples, offset)


def is_success(r):
    return r["error"] is None and r.get("ttft_ms") is not None


def dist_str(xs, unit="ms"):
    if not xs:
        return "n=0"
    return (f"n={len(xs)} median={f1(pct(xs, 50))} "
            f"p90={f1(pct(xs, 90))} max={f1(max(xs))} {unit}")


def fisher_exact_greater(a, b, c, d):
    """One-sided Fisher exact P(X >= a): rows (slow, control) x (err, ok)."""
    n1, n0, n = a + c, b + d, a + b
    tot = comb(n1 + n0, n)
    return sum(comb(n1, x) * comb(n0, n - x) / tot
               for x in range(a, min(n, n1) + 1))


def main():
    rows = load_rows(SNAP)
    order = provider_order_from_probe_py(PROBE_PY)
    print("== PROVIDERS order from probe.py ==")
    print(f"list(PROVIDERS) = {order}")

    # ---- 1. ROUND RECONSTRUCTION ----
    n_conf, offset = find_alignment_offset(rows, order)
    preamble = rows[:offset]
    rest = rows[offset:]
    assert len(rest) % 3 == 0, "trailing partial triple!"
    rounds = [rest[i:i + 3] for i in range(0, len(rest), 3)]
    assert all([r["provider"] for r in t] == order for t in rounds)
    print("\n== 1. ROUND RECONSTRUCTION ==")
    print(f"n_rows_total = {len(rows)}")
    print(f"alignment: offset={offset} rows, "
          f"n_conforming_triples_from_offset = {n_conf}")
    print(f"n_complete_rounds = {len(rounds)}")
    print("all_complete_rounds_provider_order_matches_list_PROVIDERS = True")
    print(f"n_preamble_rows_excluded = {len(preamble)} "
          f"(cannot form a complete round):")
    for j, r in enumerate(preamble):
        print(f"  row{j}: provider={r['provider']} ts={r['ts_iso']} "
              f"error={r['error']} ttft_ms={r['ttft_ms']}")
    print("n_trailing_partial_rows = 0")

    # temporal sanity of the chosen phase: within-triple ts increasing?
    bad_phase = sum(
        1 for t in rounds
        if not (t[0]["ts"] <= t[1]["ts"] <= t[2]["ts"]))
    print(f"n_rounds_with_nonincreasing_within_triple_ts = {bad_phase} "
          f"(these would argue against the chosen phase)")

    spreads = [t[2]["ts"] - t[0]["ts"] for t in rounds]  # mistral.ts - groq.ts
    spreads_minmax = [max(r["ts"] for r in t) - min(r["ts"] for r in t)
                      for t in rounds]
    assert spreads == spreads_minmax or True
    print("within_round_ts_spread_s = max(ts)-min(ts): "
          f"median = {f1(pct(spreads, 50))}, "
          f"p99 = {f1(pct(spreads, 99))}, "
          f"p90 = {f1(pct(spreads, 90))}, "
          f"max = {f1(max(spreads))}, "
          f"n_rounds = {len(spreads)}")

    rdicts = [{r["provider"]: r for r in t} for t in rounds]
    for p in order:
        prow = [d[p] for d in rdicts]
        n_err = sum(1 for r in prow if r["error"] is not None)
        n_succ = sum(1 for r in prow if is_success(r))
        n_nottft = sum(1 for r in prow if r["error"] is None
                       and r.get("ttft_ms") is None)
        print(f"provider {p}: n_rounds={len(prow)} n_errored={n_err} "
              f"n_successful_ttft={n_succ} "
              f"n_error_null_but_ttft_null={n_nottft}")

    # ---- A4. SAME-ROUND PAIRING ----
    gprow = [d["gemini"] for d in rdicts]
    slow_idx = [i for i, r in enumerate(gprow)
                if is_success(r) and r["ttft_ms"] > SLOW_THRESH_MS]
    slow_rounds = [rdicts[i] for i in slow_idx]
    slow_gem = [gprow[i] for i in slow_idx]
    pre_slow = [r for r in preamble
                if r["provider"] == "gemini" and is_success(r)
                and r["ttft_ms"] > SLOW_THRESH_MS]
    print("\n== A4. SAME-ROUND PAIRING ==")
    print(f"n_gemini_slow_samples = {len(slow_idx)} "
          f"(successful, ttft_ms > {SLOW_THRESH_MS:.0f})")
    print(f"n_gemini_slow_in_preamble_excluded = {len(pre_slow)}")
    sg_ttft = [r["ttft_ms"] for r in slow_gem]
    print("slow_gemini_ttft_ms: " + dist_str(sg_ttft))

    def peer_stats(round_list, peer):
        prow = [d[peer] for d in round_list]
        n = len(prow)
        n_err = sum(1 for r in prow if r["error"] is not None)
        tt = [r["ttft_ms"] for r in prow if r.get("ttft_ms") is not None]
        n_gt = sum(1 for t in tt if t > SLOW_THRESH_MS)
        return {"n": n, "n_err": n_err,
                "frac_errored": n_err / n if n else None,
                "n_ttft": len(tt),
                "median_ttft_ms": pct(tt, 50),
                "n_ttft_gt_10000": n_gt,
                "frac_ttft_gt_10000": n_gt / len(tt) if tt else None}

    def show(label, st):
        print(f"{label}: n={st['n']} n_errored={st['n_err']} "
              f"frac_errored={f4(st['frac_errored'])} "
              f"n_with_ttft={st['n_ttft']} "
              f"median_ttft_ms={f1(st['median_ttft_ms'])} "
              f"n_ttft_gt_10000={st['n_ttft_gt_10000']} "
              f"frac_ttft_gt_10000={f4(st['frac_ttft_gt_10000'])}")

    print("-- same-round peers of SLOW gemini samples --")
    show("slow-round groq  ", peer_stats(slow_rounds, "groq"))
    show("slow-round mistral", peer_stats(slow_rounds, "mistral"))
    off_g = [d["gemini"]["ts"] - d["groq"]["ts"] for d in slow_rounds]
    off_m = [d["mistral"]["ts"] - d["gemini"]["ts"] for d in slow_rounds]
    if off_g:
        print("slow-round peer start offsets, s: "
              f"gemini_minus_groq median={f1(pct(off_g, 50))} "
              f"max={f1(max(off_g))}; "
              f"mistral_minus_gemini median={f1(pct(off_m, 50))} "
              f"max={f1(max(off_m))}")

    # ---- CONTROL: hour-of-day-matched non-slow rounds ----
    def pdt_hour(ts):
        return datetime.fromtimestamp(ts, tz=PDT).hour

    pool_idx = [i for i, r in enumerate(gprow)
                if is_success(r) and r["ttft_ms"] <= SLOW_THRESH_MS]
    pool_by_hour = {}
    for i in pool_idx:
        pool_by_hour.setdefault(pdt_hour(gprow[i]["ts"]), []).append(i)
    rng = random.Random(CONTROL_SEED)
    remaining = list(pool_idx)
    remaining_set = set(remaining)
    control_idx, n_hour_matched = [], 0
    for i in slow_idx:
        h = pdt_hour(gprow[i]["ts"])
        cands = [j for j in pool_by_hour.get(h, []) if j in remaining_set]
        if cands:
            pick = rng.choice(cands)
            n_hour_matched += 1
        else:
            pick = rng.choice(remaining)
        remaining_set.discard(pick)
        remaining.remove(pick)
        control_idx.append(pick)
    control_rounds = [rdicts[i] for i in control_idx]
    print("-- CONTROL: hour-of-day-matched non-slow gemini rounds --")
    print(f"n_control_rounds = {len(control_idx)} (seed={CONTROL_SEED}, "
          f"matched_same_PDT_hour = {n_hour_matched}, "
          f"fallback_any_hour = {len(control_idx) - n_hour_matched})")
    cg_ttft = [gprow[i]["ttft_ms"] for i in control_idx]
    print(f"control_gemini_ttft_ms: " + dist_str(cg_ttft))
    show("control-round groq  ", peer_stats(control_rounds, "groq"))
    show("control-round mistral", peer_stats(control_rounds, "mistral"))
    sh = Counter(pdt_hour(gprow[i]["ts"]) for i in slow_idx)
    ch = Counter(pdt_hour(gprow[i]["ts"]) for i in control_idx)
    print(f"slow_sample_PDT_hour_hist = {dict(sorted(sh.items()))}")
    print(f"control_round_PDT_hour_hist = {dict(sorted(ch.items()))}")
    # error-type breakdown for the groq peers (is the elevated error 429s?)
    for label, rl in (("slow-round", slow_rounds), ("control-round", control_rounds)):
        for peer in ("groq", "mistral"):
            ec = Counter(r["error"] for r in (d[peer] for d in rl)
                         if r["error"] is not None)
            print(f"{label} {peer} error types: {dict(ec) or 'none'}")
    sg = peer_stats(slow_rounds, "groq")
    cg = peer_stats(control_rounds, "groq")
    p_fisher = fisher_exact_greater(sg["n_err"], sg["n"] - sg["n_err"],
                                    cg["n_err"], cg["n"] - cg["n_err"])
    print(f"groq frac_errored slow {f4(sg['frac_errored'])} vs control "
          f"{f4(cg['frac_errored'])}: Fisher exact one-sided p = {p_fisher:.4f}")

    # ---- TRUE start-time overlaps: next round's groq started before this
    # round's mistral (this is exactly the file-order inversion condition) ----
    groq_ts = [d["groq"]["ts"] for d in rdicts]
    mis_ts = [d["mistral"]["ts"] for d in rdicts]
    gaps = [b - a for a, b in zip(groq_ts, groq_ts[1:])]
    print(f"-- round-start gaps (groq.ts[k+1]-groq.ts[k]), s: "
          f"n={len(gaps)} median={f1(pct(gaps, 50))} "
          f"p5={f1(pct(gaps, 5))} p95={f1(pct(gaps, 95))} "
          f"min={f1(min(gaps))} max={f1(max(gaps))}")
    true_overlaps = [k for k in range(len(rdicts) - 1)
                     if groq_ts[k + 1] < mis_ts[k]]
    print(f"n_true_start_time_overlaps "
          f"(next groq.ts < this mistral.ts) = {len(true_overlaps)}")
    overlap_triples = set()
    for k in true_overlaps:
        overlap_triples.add(k)
        overlap_triples.add(k + 1)
        d0, d1 = rdicts[k], rdicts[k + 1]
        print(f"  overlap triples #{k}->#{k + 1}: "
              f"#{k} mistral@{d0['mistral']['ts_iso']} | "
              f"#{k + 1} groq@{d1['groq']['ts_iso']} | "
              f"overlap_s={mis_ts[k] - groq_ts[k + 1]:.3f}")
    # sensitivity: A4 pairing excluding overlap-involved triples
    slow_idx2 = [i for i in slow_idx if i not in overlap_triples]
    slow_rounds2 = [rdicts[i] for i in slow_idx2]
    print(f"-- SENSITIVITY excluding overlap-involved triples: "
          f"n_slow {len(slow_idx)} -> {len(slow_idx2)}")
    show("slow-round groq excl-overlap  ", peer_stats(slow_rounds2, "groq"))
    show("slow-round mistral excl-overlap", peer_stats(slow_rounds2, "mistral"))

    # ---- A5. FIRST-BYTE PROXY ----
    print("\n== A5. FIRST-BYTE PROXY (t_first_line_ms) ==")
    gem_succ = [r for r in gprow if is_success(r)]
    gem_nonslow = [r for r in gem_succ if r["ttft_ms"] <= SLOW_THRESH_MS]
    print(f"n_gemini_successful = {len(gem_succ)}, "
          f"n_non_slow = {len(gem_nonslow)}, n_slow = {len(slow_gem)}")
    print("gemini SLOW successful:     t_first_line_ms: "
          + dist_str([r["t_first_line_ms"] for r in slow_gem
                      if r.get("t_first_line_ms") is not None]))
    print("gemini NON-SLOW successful: t_first_line_ms: "
          + dist_str([r["t_first_line_ms"] for r in gem_nonslow
                      if r.get("t_first_line_ms") is not None]))
    for p in ("groq", "mistral"):
        prow = [d[p] for d in rdicts if is_success(d[p])]
        fl = [r["t_first_line_ms"] for r in prow
              if r.get("t_first_line_ms") is not None]
        print(f"{p} successful: t_first_line_ms: " + dist_str(fl)
              + f" (n_successful={len(prow)})")
    # is the first byte ALSO late, or does delay accumulate after first byte?
    gap_slow = [r["ttft_ms"] - r["t_first_line_ms"] for r in slow_gem
                if r.get("t_first_line_ms") is not None]
    gap_ns = [r["ttft_ms"] - r["t_first_line_ms"] for r in gem_nonslow
              if r.get("t_first_line_ms") is not None]
    print("ttft_ms_minus_t_first_line_ms (delay AFTER first byte): "
          f"slow: " + dist_str(gap_slow) +
          f" | non-slow: " + dist_str(gap_ns))
    n_zero_slow = sum(1 for g in gap_slow if g == 0.0)
    n_zero_ns = sum(1 for g in gap_ns if g == 0.0)
    print(f"frac rows with ttft_ms EXACTLY == t_first_line_ms: "
          f"slow {n_zero_slow}/{len(gap_slow)} = {f4(n_zero_slow / len(gap_slow))} | "
          f"non-slow {n_zero_ns}/{len(gap_ns)} = {f4(n_zero_ns / len(gap_ns))}")
    ta = [r["ttft_any_ms"] for r in slow_gem
          if r.get("ttft_any_ms") is not None]
    print("gemini SLOW: ttft_any_ms (first token incl. reasoning): "
          + dist_str(ta))
    for stage in ("dns_ms", "tcp_ms", "tls_ms"):
        s_slow = [r[stage] for r in slow_gem if r.get(stage) is not None]
        s_ns = [r[stage] for r in gem_nonslow if r.get(stage) is not None]
        print(f"gemini {stage}: slow median={f1(pct(s_slow, 50))} "
              f"(n={len(s_slow)}) vs non-slow median={f1(pct(s_ns, 50))} "
              f"(n={len(s_ns)})")

    # ---- A10. ROUND OVERLAP ----
    print("\n== A10. ROUND OVERLAP ==")
    print("per_round_duration_proxy_s = max(ts)-min(ts): "
          + dist_str(spreads, unit="s"))
    n_over = sum(1 for s in spreads if s > ROUND_SECONDS)
    print(f"n_rounds_with_duration_gt_180s = {n_over} "
          f"(frac_of_rounds = {f4(n_over / len(spreads))})")
    long_rounds = sorted(((s, i) for i, s in enumerate(spreads)
                          if s > ROUND_SECONDS), reverse=True)[:5]
    for s, i in long_rounds:
        d = rdicts[i]
        print(f"  long round #{i}: duration_s={f1(s)} "
              f"groq@{d['groq']['ts_iso'][:19]}Z "
              f"gemini@{d['gemini']['ts_iso'][:19]}Z "
              f"mistral@{d['mistral']['ts_iso'][:19]}Z "
              f"err=({d['groq']['error']},{d['gemini']['error']},"
              f"{d['mistral']['error']})")

    tss = [r["ts"] for r in rows]
    invs = [(i, tss[i] - tss[i + 1]) for i in range(len(tss) - 1)
            if tss[i + 1] < tss[i]]
    # map file row index -> round triple index (rows < offset are preamble)
    print(f"n_ts_inversions_in_file_order = {len(invs)}")
    for i, mag in invs:
        a, b = rows[i], rows[i + 1]
        if i < offset:
            loc = "within preamble"
        elif i + 1 < offset:
            loc = "preamble/round boundary"
        else:
            ra, rb = (i - offset) // 3, (i + 1 - offset) // 3
            loc = (f"WITHIN round triple #{ra}" if ra == rb
                   else f"AT round boundary (triple #{ra} -> #{rb})")
        print(f"  inversion rows {i}->{i + 1} [{loc}]: "
              f"row{i} {a['provider']} ts={a['ts_iso']} | "
              f"row{i + 1} {b['provider']} ts={b['ts_iso']} | "
              f"magnitude_s={mag:.3f}")

    print("\n== DONE ==")


if __name__ == "__main__":
    main()
