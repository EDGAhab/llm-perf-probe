#!/usr/bin/env python3
"""Round 2: typo/number hygiene checks for the SIGMETRICS 2027 Major Revision.

Reads ONLY the frozen snapshot (read-only). Verifies four round-1 numbers
suspected of typos / inconsistencies:

  T1. t_first_line == ttft: among the 1547 successful gemini rows, how many
      slow (151) and non-slow rows have ttft_ms == t_first_line_ms? Round-1
      ledger wrote 151/151 and 1395/1395 (sums to 1546 != 1547): find the
      1547th row (null? unequal?) and report exact counts.
  T2. New-schema successful gemini count: 773 or 774? (round-1 used both in
      different places: schema-split line said NEW n=774; figure caption/text
      mixed 773/774.)
  T3. 12h-bin slow-sample-rate minimum: recompute (UTC-anchored 2026-09-25
      03:50 bins, slow = ttft>10s, successful gemini); confirm min = 2.33% b5.
  T4. Connection-phase subsample: 3462 new-schema rows; actual ts span in
      hours (expect ~57.7 h = 2.4 d; old text said 2.6 d, wrong).
"""
import json
from datetime import datetime, timezone

SNAP = "/home/hatch/workspace/llm-perf-probe/data/snapshot_20260929.jsonl"


def main():
    rows = [json.loads(l) for l in open(SNAP) if l.strip()]
    assert len(rows) == 6604, f"frozen snapshot must have 6604 rows, got {len(rows)}"
    print("== SANITY ==")
    print(f"total_rows: {len(rows)}")

    gem = [r for r in rows if r["provider"] == "gemini"]
    succ = [r for r in gem if r["error"] is None and r.get("ttft_ms") is not None]
    print(f"gemini successful rows (error null, ttft not null): {len(succ)}")

    # ---------------- T1 ----------------
    print("\n== T1: t_first_line_ms == ttft_ms (successful gemini) ==")
    slow = [r for r in succ if r["ttft_ms"] > 10000]
    nonslow = [r for r in succ if r["ttft_ms"] <= 10000]
    print(f"n_slow={len(slow)} n_nonslow={len(nonslow)} sum={len(slow)+len(nonslow)}")
    for label, sub in (("slow", slow), ("nonslow", nonslow)):
        eq = sum(1 for r in sub if r.get("t_first_line_ms") == r["ttft_ms"])
        null_fl = sum(1 for r in sub if r.get("t_first_line_ms") is None)
        neq = [r for r in sub
               if r.get("t_first_line_ms") is not None and r["t_first_line_ms"] != r["ttft_ms"]]
        print(f"{label}: ttft==t_first_line {eq}/{len(sub)}; "
              f"t_first_line null {null_fl}; unequal-nonnull {len(neq)}")
        for r in neq:
            print(f"  UNEQUAL row: ts={r['ts_iso']} ttft={r['ttft_ms']} "
                  f"t_first_line={r['t_first_line_ms']}")
    # which row did round-1 drop? reproduce: rows where BOTH compared non-null
    comparable = [r for r in succ
                  if r.get("t_first_line_ms") is not None and r.get("ttft_ms") is not None]
    print(f"rows with both fields non-null: {len(comparable)} (round-1 compared these)")

    # ---------------- T2 ----------------
    print("\n== T2: new-schema successful gemini count ==")
    new_succ = [r for r in gem if r.get("dns_ms") is not None
                and r["error"] is None and r.get("ttft_ms") is not None]
    old_succ = [r for r in gem if r.get("dns_ms") is None
                and r["error"] is None and r.get("ttft_ms") is not None]
    print(f"OLD (no dns_ms) successful gemini: {len(old_succ)}")
    print(f"NEW (dns_ms set)  successful gemini: {len(new_succ)}")
    print(f"sum = {len(old_succ)+len(new_succ)} (expect 1547)")
    print("round-1 schema-split line wrote OLD n=773, NEW n=774. "
          "Use the recomputed pair above; fix every 773/774 mix in text/captions.")

    # ---------------- T3 ----------------
    print("\n== T3: 12h-bin slow-rate minimum (successful gemini) ==")
    anchor = datetime(2026, 9, 25, 3, 50, 0, tzinfo=timezone.utc).timestamp()
    bins = {}
    for r in succ:
        b = int((r["ts"] - anchor) // (12 * 3600))
        bins.setdefault(b, []).append(r)
    for b in sorted(bins):
        sub = bins[b]
        k = sum(1 for r in sub if r["ttft_ms"] > 10000)
        t0 = datetime.fromtimestamp(anchor + b * 12 * 3600, tz=timezone.utc)
        print(f"b{b}: slow={k}/{len(sub)}={100*k/len(sub):.2f}% "
              f"(bin start UTC {t0.strftime('%m-%dT%H:%M')})")
    mink = min((sum(1 for r in v if r["ttft_ms"] > 10000) / len(v), b)
               for b, v in bins.items())
    print(f"minimum slow-rate bin: b{mink[1]} = {100*mink[0]:.2f}% (expect 2.33% b5)")

    # ---------------- T4 ----------------
    print("\n== T4: connection-phase subsample ts span ==")
    new_all = [r for r in rows if r.get("dns_ms") is not None]
    print(f"new-schema rows (all providers): {len(new_all)} (expect 3462)")
    ts = sorted(r["ts"] for r in new_all)
    span_h = (ts[-1] - ts[0]) / 3600
    print(f"ts span: {span_h:.2f} hours = {span_h/24:.2f} days")
    print(f"  from {datetime.fromtimestamp(ts[0], tz=timezone.utc).isoformat()} "
          f"to {datetime.fromtimestamp(ts[-1], tz=timezone.utc).isoformat()} (UTC)")
    print("expect ~57.7 h = 2.4 d; old text '2.6 d' was wrong")
    print("\n== DONE ==")


if __name__ == "__main__":
    main()
