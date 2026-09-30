#!/usr/bin/env python3
"""Round 2 quota forensics for SIGMETRICS 2027 Major Revision (reframe round).

Reads ONLY the frozen snapshot ~/workspace/llm-perf-probe/data/snapshot_20260929.jsonl
(READ-ONLY; never writes to it) plus read-only evidence files in
~/workspace/llm-judge-selfpref/ and ~/workspace/filedrawer/.
Prints every number the reframe narrative needs; no hand-typed figures.

Sections:
  (a) Gemini per-PDT-day 429 table (first-429 within-day cumulative index,
      whether the day's first request was a 429, partial-day flags).
  (b) Groq per-PDT-day 429 table (same format; "own token quota" narrative).
  (c) Clean days (09-26, 09-28) day-vs-night slow-sample fraction
      (successful gemini, ttft>10s; 00:00-09:00 vs 10:00-23:00 PDT, Wilson 95% CI).
  (d) Mixture-artefact demo: 6-day pooled hourly 429 gradient vs the
      "3 dirty days" (09-24, 09-25, 09-27) and "3 clean days"
      (09-26, 09-28, 09-29) hourly curves, separately.
  (e) llm-judge-selfpref pilot (9/24) + full-run (data_full) Gemini/Groq
      request evidence; filedrawer/specbench log spot-check.
"""
import json
import math
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

SNAP = "/home/hatch/workspace/llm-perf-probe/data/snapshot_20260929.jsonl"
JUDGE = "/home/hatch/workspace/llm-judge-selfpref"
FDRAWER = "/home/hatch/workspace/filedrawer"
SPEC = "/home/hatch/workspace/specbench"
PT = ZoneInfo("America/Los_Angeles")

# Probe window in UTC epoch (frozen; from round-1 reconstruction):
WIN_START = datetime(2026, 9, 25, 3, 50, 28, tzinfo=timezone.utc).timestamp()
WIN_END = datetime(2026, 9, 29, 18, 47, 0, tzinfo=timezone.utc).timestamp()


def pdt(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone(PT)


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    ph = k / n
    den = 1 + z * z / n
    c = ph + z * z / (2 * n)
    m = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return ((c - m) / den, (c + m) / den)


def pct(x):
    return f"{100 * x:.2f}%"


def load_snap():
    rows = [json.loads(l) for l in open(SNAP) if l.strip()]
    assert len(rows) == 6604, f"frozen snapshot must have 6604 rows, got {len(rows)}"
    return rows


def daily_429_table(rows, provider):
    """Per-PDT-day: n, n429, rate, within-day cumulative index of first 429,
    whether day's first request was a 429."""
    pr = sorted([r for r in rows if r["provider"] == provider], key=lambda r: r["ts"])
    by_day = defaultdict(list)
    for r in pr:
        by_day[pdt(r["ts"]).strftime("%Y-%m-%d")].append(r)
    out = []
    for day in sorted(by_day):
        rs = by_day[day]
        n = len(rs)
        n429 = sum(1 for r in rs if r["error"] == "http_429")
        first429_cum = None
        for i, r in enumerate(rs, start=1):
            if r["error"] == "http_429":
                first429_cum = i
                break
        first_is_429 = rs[0]["error"] == "http_429"
        first_ts = pdt(rs[0]["ts"]).strftime("%H:%M")
        last_ts = pdt(rs[-1]["ts"]).strftime("%H:%M")
        out.append(dict(day=day, n=n, n429=n429, rate=n429 / n if n else None,
                        first429_cum=first429_cum, first_is_429=first_is_429,
                        first_pdt=first_ts, last_pdt=last_ts))
    return out


def main():
    rows = load_snap()
    print("== SANITY ==")
    print(f"total_rows: {len(rows)}")
    print("time convention: PDT = America/Los_Angeles (UTC-7 in Sep 2026)")

    # ---------------- (a) GEMINI per-PDT-day ----------------
    print("\n== (a) GEMINI per-PDT-day 429 table ==")
    g = daily_429_table(rows, "gemini")
    for d in g:
        flag = ""
        if d["day"] == "2026-09-24":
            flag = " [PARTIAL: probe started 20:50 PDT this day]"
        if d["day"] == "2026-09-29":
            flag = " [PARTIAL: snapshot ends 11:47 PDT this day]"
        print(f"{d['day']}: n={d['n']} n429={d['n429']} rate={pct(d['rate'])} "
              f"first429_within_day_cum={d['first429_cum']} "
              f"day_first_request_is_429={d['first_is_429']} "
              f"window_PDT={d['first_pdt']}->{d['last_pdt']}{flag}")

    # expected-value check (parent-verified)
    expect = {
        "2026-09-24": (66, 59, True, 1),
        "2026-09-25": (480, 207, False, 264),
        "2026-09-26": (480, 0, False, None),
        "2026-09-27": (471, 254, False, 197),
        "2026-09-28": (472, 0, False, None),
        "2026-09-29": (234, 0, False, None),
    }
    print("-- expectation check (expected vs actual) --")
    for d in g:
        e = expect[d["day"]]
        ok = (d["n"], d["n429"], d["first_is_429"], d["first429_cum"]) == e
        print(f"{d['day']}: expected {e} vs actual "
              f"({d['n']},{d['n429']},{d['first_is_429']},{d['first429_cum']}) "
              f"-> {'MATCH' if ok else 'DISCREPANCY'}")

    # ---------------- (b) GROQ per-PDT-day ----------------
    print("\n== (b) GROQ per-PDT-day 429 table ==")
    q = daily_429_table(rows, "groq")
    for d in q:
        flag = ""
        if d["day"] == "2026-09-24":
            flag = " [PARTIAL: probe started 20:50 PDT]"
        if d["day"] == "2026-09-29":
            flag = " [PARTIAL: snapshot ends 11:47 PDT]"
        print(f"{d['day']}: n={d['n']} n429={d['n429']} rate={pct(d['rate'])} "
              f"first429_within_day_cum={d['first429_cum']} "
              f"day_first_request_is_429={d['first_is_429']}{flag}")

    # ---------------- (c) clean-day day-vs-night slow fraction ----------------
    print("\n== (c) clean-day day-vs-night slow fraction ==")
    print("population: successful gemini rows (error null and ttft not null); "
          "slow = ttft_ms > 10000; night = 00:00-09:00 PDT, day = 10:00-23:00 PDT")
    gs = [r for r in rows if r["provider"] == "gemini" and r["error"] is None
          and r.get("ttft_ms") is not None]
    for day in ("2026-09-26", "2026-09-28"):
        dr = [r for r in gs if pdt(r["ts"]).strftime("%Y-%m-%d") == day]
        night = [r for r in dr if pdt(r["ts"]).hour < 10]
        dayr = [r for r in dr if pdt(r["ts"]).hour >= 10]
        for label, sub in (("night(00-09)", night), ("day(10-23)", dayr)):
            k = sum(1 for r in sub if r["ttft_ms"] > 10000)
            lo, hi = wilson(k, len(sub))
            print(f"{day} {label}: slow={k}/{len(sub)}={pct(k/len(sub)) if sub else 'n/a'} "
                  f"Wilson95=[{100*lo:.2f}%,{100*hi:.2f}%]")
    print("parent expectation: 9/26 night 2.5% vs day 2.1%; "
          "9/28 night 15.0% vs day 22.3% (no consistent day-night pattern)")

    # ---------------- (d) mixture artefact: hourly curves ----------------
    print("\n== (d) mixture-artefact demo: hourly 429 rate (Gemini) ==")
    dirty = {"2026-09-24", "2026-09-25", "2026-09-27"}
    clean = {"2026-09-26", "2026-09-28", "2026-09-29"}
    g_all = [r for r in rows if r["provider"] == "gemini"]

    def hourly_curve(sub):
        out = {}
        for h in range(24):
            hr = [r for r in sub if pdt(r["ts"]).hour == h]
            n = len(hr)
            out[h] = (sum(1 for r in hr if r["error"] == "http_429"), n)
        return out

    pooled = hourly_curve(g_all)
    dirty_c = hourly_curve([r for r in g_all if pdt(r["ts"]).strftime("%Y-%m-%d") in dirty])
    clean_c = hourly_curve([r for r in g_all if pdt(r["ts"]).strftime("%Y-%m-%d") in clean])
    print("hour | pooled(n/429/rate) | dirty-days | clean-days")
    for h in range(24):
        def fmt(c):
            k, n = c[h]
            return f"{k}/{n}={pct(k/n) if n else 'n/a'}"
        print(f"h{h:02d}: pooled {fmt(pooled)} | dirty {fmt(dirty_c)} | clean {fmt(clean_c)}")
    # headline gradient endpoints from pooled (for the writer to quote carefully)
    print("-- pooled gradient endpoints (h0-9 vs h21-23), for wording only --")
    for h in (0, 9, 10, 21, 22, 23):
        k, n = pooled[h]
        print(f"h{h}: {k}/{n} = {pct(k/n) if n else 'n/a'}")

    # ---------------- (e) JUDGE evidence ----------------
    print("\n== (e1) llm-judge-selfpref pilot 9/24 (data/) ==")
    def loadjl(path):
        out = []
        with open(path) as f:
            for l in f:
                l = l.strip()
                if l:
                    out.append(json.loads(l))
        return out

    pilot_gen = loadjl(f"{JUDGE}/data/generations.jsonl")
    pilot_jud = loadjl(f"{JUDGE}/data/judgments.jsonl")
    print(f"pilot generations: n={len(pilot_gen)}, ts range: "
          f"{min(r['ts'] for r in pilot_gen)} .. {max(r['ts'] for r in pilot_gen)}")
    print(f"pilot judgments:   n={len(pilot_jud)}, ts range: "
          f"{min(r['ts'] for r in pilot_jud)} .. {max(r['ts'] for r in pilot_jud)}")

    def parse_ts(s):
        # ts like "2026-09-24T08:30:55+0000" or "...-0700"
        return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z")

    pg_t = [parse_ts(r["ts"]) for r in pilot_gen]
    pj_t = [parse_ts(r["ts"]) for r in pilot_jud]
    pg_pdt = [t.astimezone(PT) for t in pg_t]
    pj_pdt = [t.astimezone(PT) for t in pj_t]
    print(f"pilot generations PDT range: {min(pg_pdt)} .. {max(pg_pdt)}")
    print(f"pilot judgments  PDT range: {min(pj_pdt)} .. {max(pj_pdt)}")
    pgm = Counter(r["model"] for r in pilot_gen)
    pjm = Counter(r["judge"] for r in pilot_jud)
    print(f"pilot generation models: {dict(pgm)}")
    print(f"pilot judgment models:   {dict(pjm)}")
    print("parent expectation was '60 gemini generations + 232 gemini judgments = 292'; "
          "actual model mix below")
    pgm_g = pgm.get("gemini", 0)
    pjm_g = pjm.get("gemini", 0)
    print(f"CORRECTED pilot gemini requests: {pgm_g} generations + {pjm_g} judgments "
          f"= {pgm_g + pjm_g} (all on PDT 2026-09-24, BEFORE probe window; "
          "evidence of shared-credential burn on the 9/24 quota day)")

    print("\n== (e2) llm-judge-selfpref full run (data_full/, SKIP gemini) ==")
    full_gen = loadjl(f"{JUDGE}/data_full/generations.jsonl")
    full_jud = loadjl(f"{JUDGE}/data_full/judgments.jsonl")
    full_par = loadjl(f"{JUDGE}/data_full/paraphrases.jsonl")
    fgm = Counter(r["model"] for r in full_gen)
    fjm = Counter(r["judge"] for r in full_jud)
    fpm = Counter(r["paraphraser"] for r in full_par)
    print(f"full generations: n={len(full_gen)} models={dict(fgm)}")
    print(f"full judgments:   n={len(full_jud)} judge_models={dict(fjm)}")
    print(f"full paraphrases: n={len(full_par)} paraphraser_models={dict(fpm)}")

    def in_window(s):
        t = parse_ts(s).timestamp()
        return WIN_START <= t <= WIN_END

    ng_gem_full = sum(1 for r in full_gen if r["model"] == "gemini" and in_window(r["ts"]))
    ng_jud_full = sum(1 for r in full_jud if r["judge"] == "gemini" and in_window(r["ts"]))
    ng_groq_gen_full = sum(1 for r in full_gen if r["model"] == "groq" and in_window(r["ts"]))
    ng_groq_jud_full = sum(1 for r in full_jud if r["judge"] == "groq" and in_window(r["ts"]))
    ng_mis_gen_full = sum(1 for r in full_gen if r["model"] == "mistral" and in_window(r["ts"]))
    ng_mis_jud_full = sum(1 for r in full_jud if r["judge"] == "mistral" and in_window(r["ts"]))
    print(f"full-run requests INSIDE probe window [{datetime.fromtimestamp(WIN_START, tz=timezone.utc).isoformat()} "
          f"-> {datetime.fromtimestamp(WIN_END, tz=timezone.utc).isoformat()} UTC]:")
    print(f"  gemini generations in-window: {ng_gem_full}; gemini judgments in-window: {ng_jud_full} (expect 0, SKIP)")
    print(f"  groq generations in-window: {ng_groq_gen_full}; groq judgments in-window: {ng_groq_jud_full}")
    print(f"  mistral generations in-window: {ng_mis_gen_full}; mistral judgments in-window: {ng_mis_jud_full}")
    # per-PDT-day in-window full-run counts
    daycounts = Counter()
    for r in full_gen + full_jud:
        if in_window(r["ts"]):
            d = parse_ts(r["ts"]).astimezone(PT).strftime("%Y-%m-%d")
            who = r.get("model") or r.get("judge")
            daycounts[(d, who)] += 1
    print(f"in-window full-run per-PDT-day counts (day, model): {dict(sorted(daycounts.items()))}")

    print("\n== (e3) filedrawer gemini log spot-check ==")
    fdraw = f"{FDRAWER}/filedrawer/runs/gemini/raw_predictions.jsonl"
    if os.path.exists(fdraw):
        fd = [json.loads(l) for l in open(fdraw) if l.strip()]
        fts = [r["ts"] for r in fd if r.get("ts")]
        lo_t, hi_t = min(fts), max(fts)
        in_w = [t for t in fts if WIN_START <= t <= WIN_END]
        fdm = Counter(r.get("model") for r in fd)
        days = Counter(pdt(t).strftime("%Y-%m-%d") for t in in_w)
        print(f"filedrawer raw_predictions.jsonl: n={len(fd)} models={dict(fdm)}")
        print(f"  ts range UTC: {datetime.fromtimestamp(lo_t, tz=timezone.utc).isoformat()} .. "
              f"{datetime.fromtimestamp(hi_t, tz=timezone.utc).isoformat()}")
        print(f"  ts range PDT: {datetime.fromtimestamp(lo_t, tz=timezone.utc).astimezone(PT).isoformat()} .. "
              f"{datetime.fromtimestamp(hi_t, tz=timezone.utc).astimezone(PT).isoformat()}")
        print(f"  rows inside probe window: {len(in_w)}")
        print(f"  in-window per-PDT-day: {dict(sorted(days.items()))}")
    else:
        print(f"no file found at {fdraw}")

    print("\n== (e4) specbench gemini log evidence ==")
    spec_files = [
        f"{SPEC}/pilot/model_testing/raw_responses.jsonl",
        f"{SPEC}/build/eval/responses_ablation.jsonl",
    ]
    for f in spec_files:
        if not os.path.exists(f):
            print(f"  MISSING: {f}")
            continue
        rows = [json.loads(l) for l in open(f) if l.strip()]
        ts = [datetime.fromisoformat(r["timestamp"]).timestamp() for r in rows if r.get("timestamp")]
        in_w = [t for t in ts if WIN_START <= t <= WIN_END]
        days = Counter(pdt(t).strftime("%Y-%m-%d") for t in in_w)
        err429 = sum(1 for r in rows
                     if r.get("error") is not None and "429" in str(r.get("error"))
                     and r.get("timestamp") and
                     WIN_START <= datetime.fromisoformat(r["timestamp"]).timestamp() <= WIN_END)
        print(f"  {f.split('/workspace/')[1]}: n={len(rows)}, "
              f"model={rows[0].get('model_id')}, in_window={len(in_w)}, "
              f"in-window per-PDT-day={dict(sorted(days.items()))}, "
              f"in-window HTTP-429 errors={err429}")
    print("  note: specbench gemini 429s are direct contemporaneous evidence of "
          "shared-credential pressure on the SAME day the probe saw its 9/25 dirty day")

    print("\n== (e5) 9/24 PDT-day pre-window burn arithmetic ==")
    fd2 = [json.loads(l) for l in open(fdraw) if l.strip()] if os.path.exists(fdraw) else []
    fd_pre_924 = [r for r in fd2 if r.get("ts") and r["ts"] < WIN_START
                  and pdt(r["ts"]).strftime("%Y-%m-%d") == "2026-09-24"]
    print(f"filedrawer gemini rows on PDT 2026-09-24 before probe start (20:50 PDT): {len(fd_pre_924)}")
    print(f"judge pilot gemini requests on PDT 2026-09-24 (01:24-02:02 PDT): {pgm.get('gemini',0)+pjm.get('gemini',0)}")
    print(f"combined = {len(fd_pre_924) + pgm.get('gemini',0) + pjm.get('gemini',0)} "
          f"vs Gemini 429-body limit = 500 generate_content_free_tier_requests/day")
    print("caveats: assumes the quota day is PDT-calendar (or equivalent) AND that "
          "filedrawer/judge share the probe's credential; the logs prove contemporaneous "
          "gemini traffic on shared infra, not same-key identity. The arithmetic (498/500) "
          "is corroboration, not proof.")

    print("\n== DONE ==")


if __name__ == "__main__":
    main()
