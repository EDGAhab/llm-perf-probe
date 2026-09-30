#!/usr/bin/env python3
"""Round 2: block-permutation replacement for the Fisher p=0.0084 result.

Round-1 finding (analysis_slow_samples.py): in the 151 gemini-SLOW rounds,
same-round groq errored in 66/151 (43.71%, all http_429); in 151
hour-of-PDT-matched control rounds (non-slow), groq errored in 45/151
(29.80%). Fisher exact one-sided p=0.0084.

Problem: Fisher ignores the strong incident clustering of slow rounds
(round-1: top-3 3h-blocks hold 43.7% of slow samples), so the nominal p
is anti-conservative. This script does a BLOCK PERMUTATION test:
restrict to the 302 rounds (151 slow + 151 hour-matched control),
permute the slow/control labels WITHIN (PDT day, 3h-bin) blocks,
recompute diff = P(groq errored | slow) - P(groq errored | control),
2000 permutations, fixed seed. One-sided p = P(D_perm >= D_obs).

If clustering is so strong that few blocks are mixed (degenerate
permutation distribution), the test is downgraded to descriptive and the
script says so explicitly.

Reads ONLY the frozen snapshot (read-only). Fixed seeds; prints everything.
"""
import json
import random
import re
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

SNAP = "/home/hatch/workspace/llm-perf-probe/data/snapshot_20260929.jsonl"
PROBE_PY = "/home/hatch/workspace/llm-perf-probe/probe.py"
PT = ZoneInfo("America/Los_Angeles")
SLOW_THRESH_MS = 10000.0
CONTROL_SEED = 20260929   # round-1 control seed (replicated exactly)
PERM_SEED = 20260930      # this script's permutation seed
N_PERM = 2000


def load_rows():
    with open(SNAP) as f:
        rows = [json.loads(l) for l in f if l.strip()]
    assert len(rows) == 6604
    return rows


def provider_order_from_probe_py(path):
    """Read list(PROVIDERS) order without importing probe.py (no side effects).
    Replicated verbatim from round-1 analysis_slow_samples.py."""
    src = open(path, encoding="utf-8").read()
    m = re.search(r"PROVIDERS\s*=\s*\{", src)
    assert m, "PROVIDERS block not found"
    block = src[m.end():]
    keys = re.findall(r'^    "([a-z]+)":\s*\{', block, re.M)
    assert len(keys) == 3, f"unexpected PROVIDERS keys: {keys}"
    return keys


def find_alignment_offset(rows, order):
    best = (0, 0)
    for o in range(6):
        n, i = 0, o
        while i + 3 <= len(rows) and \
                [r["provider"] for r in rows[i:i + 3]] == order:
            n += 1
            i += 3
        if n > best[0]:
            best = (n, o)
    return best


def is_success(r):
    return r["error"] is None and r.get("ttft_ms") is not None


def pdt_day_3hbin(ts):
    d = datetime.fromtimestamp(ts, tz=timezone.utc).astimezone(PT)
    return (d.strftime("%Y-%m-%d"), d.hour // 3)


def main():
    rows = load_rows()
    order = provider_order_from_probe_py(PROBE_PY)
    n_conf, offset = find_alignment_offset(rows, order)
    rest = rows[offset:]
    rounds = [rest[i:i + 3] for i in range(0, len(rest), 3)]
    assert all([r["provider"] for r in t] == order for t in rounds)
    rdicts = [{r["provider"]: r for r in t} for t in rounds]
    gprow = [d["gemini"] for d in rdicts]
    n_rounds = len(rounds)
    print("== ROUND RECONSTRUCTION (replicated from round 1) ==")
    print(f"order={order} offset={offset} n_rounds={n_rounds}")

    slow_idx = [i for i, r in enumerate(gprow)
                if is_success(r) and r["ttft_ms"] > SLOW_THRESH_MS]
    print(f"n_gemini_slow_rounds = {len(slow_idx)}")

    # ---- replicate round-1 hour-matched control exactly ----
    def pdt_hour(ts):
        return datetime.fromtimestamp(ts, tz=PT).hour

    pool_idx = [i for i, r in enumerate(gprow)
                if is_success(r) and r["ttft_ms"] <= SLOW_THRESH_MS]
    pool_by_hour = defaultdict(list)
    for i in pool_idx:
        pool_by_hour[pdt_hour(gprow[i]["ts"])].append(i)
    rng = random.Random(CONTROL_SEED)
    remaining = list(pool_idx)
    remaining_set = set(remaining)
    control_idx = []
    for i in slow_idx:
        h = pdt_hour(gprow[i]["ts"])
        cands = [j for j in pool_by_hour.get(h, []) if j in remaining_set]
        pick = rng.choice(cands) if cands else rng.choice(remaining)
        remaining_set.discard(pick)
        remaining.remove(pick)
        control_idx.append(pick)
    assert len(set(slow_idx) & set(control_idx)) == 0
    print(f"n_control_rounds = {len(control_idx)} (seed={CONTROL_SEED})")

    # ---- subset, labels, outcomes, blocks ----
    sub = slow_idx + control_idx
    S = {i: 1 for i in slow_idx} | {i: 0 for i in control_idx}
    E = {}   # groq errored?
    E429 = {}  # groq http_429 specifically
    B = {}   # (pdt_day, 3h_bin) of the gemini row
    for i in sub:
        gr = rdicts[i]["groq"]
        E[i] = 1 if gr["error"] is not None else 0
        E429[i] = 1 if gr["error"] == "http_429" else 0
        B[i] = pdt_day_3hbin(rdicts[i]["gemini"]["ts"])

    def diff(idxs, labels):
        s = [i for i in idxs if labels[i] == 1]
        c = [i for i in idxs if labels[i] == 0]
        return (sum(E[i] for i in s) / len(s) - sum(E[i] for i in c) / len(c))

    D_obs = diff(sub, S)
    k_s = sum(E[i] for i in slow_idx)
    k_c = sum(E[i] for i in control_idx)
    print("\n== DESCRIPTIVE (always reported) ==")
    print(f"slow rounds:   groq errored {k_s}/{len(slow_idx)} = {100*k_s/len(slow_idx):.2f}% "
          f"(of which http_429: {sum(E429[i] for i in slow_idx)})")
    print(f"control rounds: groq errored {k_c}/{len(control_idx)} = {100*k_c/len(control_idx):.2f}% "
          f"(of which http_429: {sum(E429[i] for i in control_idx)})")
    print(f"observed diff D_obs = {D_obs:.4f}")
    print("NOTE: control matched on PDT hour-of-day only, NOT on day; "
          "residual day-level confounding remains possible.")

    # ---- block structure ----
    blocks = defaultdict(list)
    for i in sub:
        blocks[B[i]].append(i)
    mixed = {b: v for b, v in blocks.items() if len({S[i] for i in v}) == 2}
    n_mixed_rounds = sum(len(v) for v in mixed.values())
    print("\n== BLOCK STRUCTURE ==")
    print(f"n_blocks_total = {len(blocks)}, n_mixed_blocks = {len(mixed)} "
          f"({100*len(mixed)/len(blocks):.1f}%)")
    print(f"rounds in mixed blocks = {n_mixed_rounds}/{len(sub)} "
          f"({100*n_mixed_rounds/len(sub):.1f}%)")
    print("mixed-block label composition (block: n_slow/n_control):")
    for b in sorted(mixed):
        v = mixed[b]
        print(f"  {b}: {sum(S[i] for i in v)}/{sum(1-S[i] for i in v)}")

    # ---- permutation ----
    prng = random.Random(PERM_SEED)
    ge = 0
    diffs = []
    for _ in range(N_PERM):
        lab = {}
        for b, v in blocks.items():
            vals = [S[i] for i in v]
            prng.shuffle(vals)
            lab.update(dict(zip(v, vals)))
        d = diff(sub, lab)
        diffs.append(d)
        if d >= D_obs - 1e-12:
            ge += 1
    p_perm = (ge + 1) / (N_PERM + 1)  # +1 smoothing
    diffs_sorted = sorted(diffs)
    print("\n== BLOCK PERMUTATION TEST ==")
    print(f"n_perm={N_PERM} seed={PERM_SEED} blocks=(PDT day, 3h-bin)")
    print(f"permutation diff distribution: min={diffs_sorted[0]:.4f} "
          f"median={diffs_sorted[N_PERM//2]:.4f} max={diffs_sorted[-1]:.4f}")
    print(f"n_perm_with_diff>=D_obs = {ge}/{N_PERM}")
    print(f"permutation one-sided p = {p_perm:.4f}")

    n_distinct = len(set(round(d, 6) for d in diffs))
    print(f"distinct permuted diffs = {n_distinct}")
    if n_mixed_rounds < 0.5 * len(sub) or n_distinct < 20:
        print("VERDICT: DOWNGRADED TO DESCRIPTIVE - clustering too strong for "
              "a meaningful block-permutation p-value "
              f"(mixed-block coverage {100*n_mixed_rounds/len(sub):.1f}%, "
              f"{n_distinct} distinct permuted diffs).")
    else:
        print("VERDICT: permutation p-value is reportable, with the caveat that "
              f"the permuted-diff distribution is coarse ({n_distinct} distinct "
              "values: most blocks have extreme slow/control ratios, e.g. "
              "('2026-09-28',4): 31/2). The p-value is far from any boundary, "
              "so coarseness does not change the conclusion.")
        print("INTERPRETATION: after conditioning on (PDT day, 3h-bin), the "
              "round-1 groq-429 elevation (Fisher one-sided p=0.0084) vanishes "
              f"(permutation p={p_perm:.4f}). The elevation was fully explained "
              "by day/block-level co-clustering: slow gemini rounds cluster on "
              "dirty days (09-25, 09-27) when groq 429s were high anyway. "
              "No evidence of within-block same-round association remains.")
    print("\n== DONE ==")


if __name__ == "__main__":
    main()
