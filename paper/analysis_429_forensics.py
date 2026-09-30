#!/usr/bin/env python3
"""Task A1+A2: 429 forensics for SIGMETRICS 2027 Major Revision.

Reads the frozen snapshot ~/workspace/llm-perf-probe/data/snapshot_20260929.jsonl
(READ-ONLY; never writes to it) and prints every number the paper needs.
"""
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone

SNAP = "/home/hatch/workspace/llm-perf-probe/data/snapshot_20260929.jsonl"
PDT_OFFSET = -7 * 3600  # PDT = UTC-7


def pdt_hour_and_date(ts):
    d = datetime.fromtimestamp(ts + PDT_OFFSET, tz=timezone.utc)
    return d.hour, d.strftime("%Y-%m-%d")


def utc_date(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def pctile(sorted_vals, q):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * q
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def main():
    rows = []
    with open(SNAP) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))

    print("== SANITY ==")
    print(f"total_rows: {len(rows)}")

    # ---------- 7. Overall per-provider totals ----------
    print("\n== OVERALL PER-PROVIDER TOTALS ==")
    for p in ("groq", "gemini", "mistral"):
        pr = [r for r in rows if r["provider"] == p]
        n = len(pr)
        succ = sum(1 for r in pr if r["error"] is None)
        e429 = sum(1 for r in pr if r["error"] == "http_429")
        to = sum(1 for r in pr if r["error"] == "timeout")
        e5xx = sum(1 for r in pr if r["error"] == "http_5xx")
        exc = sum(1 for r in pr if r["error"] and str(r["error"]).startswith("exception"))
        other = n - succ - e429 - to - e5xx - exc
        print(f"{p}: rows={n} success={succ} http_429={e429} timeout={to} "
              f"http_5xx={e5xx} exception={exc} other_error={other}")

    # ---------- 1. GROQ 429s ----------
    print("\n== GROQ 429 FORENSICS ==")
    g429 = [r for r in rows if r["provider"] == "groq" and r["error"] == "http_429"]
    print(f"groq_429_rows_total: {len(g429)}")
    bodies = [r.get("error_body") for r in g429 if r.get("error_body")]
    print(f"groq_429_rows_with_nonnull_body: {len(bodies)}")

    limit_type_counts = Counter()
    lim_re = re.compile(r"Limit\s+(\d+),\s*Used\s+(\d+)", re.I)
    req_re = re.compile(r"Requested\s+(\d+)", re.I)
    ratios, useds, limits, requesteds = [], [], [], []
    body_samples = {}
    for b in bodies:
        t = "other"
        if re.search(r"tokens per day|\bTPD\b", b, re.I):
            t = "tokens per day (TPD)"
        elif re.search(r"requests per day|\bRPD\b", b, re.I):
            t = "requests per day (RPD)"
        elif re.search(r"tokens per minute|\bTPM\b", b, re.I):
            t = "tokens per minute (TPM)"
        elif re.search(r"requests per minute|\bRPM\b", b, re.I):
            t = "requests per minute (RPM)"
        limit_type_counts[t] += 1
        m = lim_re.search(b)
        if m:
            lim = int(m.group(1))
            used = int(m.group(2))
            limits.append(lim)
            useds.append(used)
            if lim > 0:
                ratios.append(used / lim)
        mr = req_re.search(b)
        if mr:
            requesteds.append(int(mr.group(1)))
        body_samples.setdefault(t, b[:400])
    print(f"groq_limit_type_counts: {dict(limit_type_counts)}")
    print(f"groq_limit_numbers_extracted: n={len(ratios)} (of {len(bodies)} bodies)")
    for name, vals in (("used_limit_ratio", ratios), ("used", useds), ("limit", limits)):
        sv = sorted(vals)
        if sv:
            print(f"groq_{name}: median={pctile(sv,0.5):.6f} p10={pctile(sv,0.1):.6f} "
                  f"p90={pctile(sv,0.9):.6f} min={sv[0]:.6f} max={sv[-1]:.6f}")
    print(f"groq_distinct_limit_values: {sorted(set(limits))}")
    print(f"groq_distinct_used_minmax: min={min(useds) if useds else None} "
          f"max={max(useds) if useds else None}")
    if requesteds:
        sr = sorted(requesteds)
        print(f"groq_requested_tokens: median={pctile(sr,0.5):.1f} distinct={sorted(set(sr))}")

    # hourly 429 rate (PDT)
    groq_rows = [r for r in rows if r["provider"] == "groq"]
    hourly_all = Counter()
    hourly_429 = Counter()
    for r in groq_rows:
        h, _ = pdt_hour_and_date(r["ts"])
        hourly_all[h] += 1
        if r["error"] == "http_429":
            hourly_429[h] += 1
    print("\ngroq_hourly_429_rate_PDT (hour: rate | 429s / n):")
    hourly_series_groq = []
    for h in range(24):
        n = hourly_all[h]
        rate = hourly_429[h] / n if n else None
        hourly_series_groq.append({"hour": h, "n": n,
                                   "n_429": hourly_429[h],
                                   "rate": round(rate, 4) if rate is not None else None})
        print(f"  {h:02d}: rate={rate:.4f} | {hourly_429[h]}/{n}" if n
              else f"  {h:02d}: no rows")

    # per-day 429 rates (PDT days)
    daily_all = Counter()
    daily_429 = Counter()
    for r in groq_rows:
        _, d = pdt_hour_and_date(r["ts"])
        daily_all[d] += 1
        if r["error"] == "http_429":
            daily_429[d] += 1
    print("\ngroq_per_PDT_day_429_rate:")
    for d in sorted(daily_all):
        print(f"  {d}: rate={daily_429[d]/daily_all[d]:.4f} | {daily_429[d]}/{daily_all[d]}")

    # sawtooth: per-day x hour matrix
    print("\ngroq_per_PDT_day_hour_429_rate (day x hour, rate; n<5 shown as -):")
    for d in sorted(daily_all):
        cells = []
        for h in range(24):
            sub = [r for r in groq_rows if pdt_hour_and_date(r["ts"]) == (h, d)]
            if len(sub) < 5:
                cells.append("  -   ")
            else:
                cells.append(f"{sum(1 for r in sub if r['error']=='http_429')/len(sub):.2f}")
        print(f"  {d}: " + " ".join(cells))

    # ---------- 2. GROQ daily token burn ----------
    print("\n== GROQ DAILY TOKEN BURN (successful rows, UTC date) ==")
    burn = defaultdict(lambda: [0, 0])  # date -> [tokens, n_requests]
    for r in rows:
        if r["provider"] == "groq" and r["error"] is None:
            d = utc_date(r["ts"])
            pt = r.get("prompt_tokens") or 0
            ct = r.get("completion_tokens") or 0
            burn[d][0] += pt + ct
            burn[d][1] += 1
    burn_series = {}
    for d in sorted(burn):
        print(f"  {d}: tokens={burn[d][0]} requests={burn[d][1]}")
        burn_series[d] = {"tokens": burn[d][0], "requests": burn[d][1]}

    # ---------- 3. Groq error_headers ----------
    print("\n== GROQ 429 error_headers ==")
    rem_req = Counter()
    rem_tok = Counter()
    with_hdr = sum(1 for r in g429 if r.get("error_headers"))
    print(f"groq_429_rows_with_nonnull_headers: {with_hdr} (of {len(g429)})")
    for r in g429:
        hdr = r.get("error_headers") or {}
        rem_req[str(hdr.get("x-ratelimit-remaining-requests"))] += 1
        rem_tok[str(hdr.get("x-ratelimit-remaining-tokens"))] += 1
    print(f"groq_x-ratelimit-remaining-requests_distinct: {dict(rem_req)}")
    print(f"groq_x-ratelimit-remaining-tokens_distinct: {dict(rem_tok)}")

    # ---------- 4. GEMINI 429s ----------
    print("\n== GEMINI 429 FORENSICS ==")
    m429 = [r for r in rows if r["provider"] == "gemini" and r["error"] == "http_429"]
    print(f"gemini_429_rows_total: {len(m429)}")
    mbodies = [r.get("error_body") for r in m429 if r.get("error_body")]
    print(f"gemini_429_rows_with_nonnull_body: {len(mbodies)}")

    metric_re = re.compile(r"quota exceeded for metric:?\s*([\w./-]+)", re.I)
    limit_re = re.compile(r"limit[:\s]+(\d+)", re.I)
    model_re = re.compile(r"model:\s*([\w.\-]+)", re.I)
    metric_limit = Counter()
    body_model_names = Counter()
    retry_vals = Counter()
    for b in mbodies:
        mm = metric_re.search(b)
        ml = limit_re.search(b)
        metric_limit[(mm.group(1) if mm else "UNMATCHED", ml.group(1) if ml else "UNMATCHED")] += 1
        mmo = model_re.search(b)
        body_model_names[mmo.group(1) if mmo else "UNMATCHED"] += 1
        mr = re.search(r"retry in\s+([\d.]+)s", b, re.I)
        if mr:
            retry_vals[round(float(mr.group(1)), 1)] += 1
    print("gemini_distinct_metric_limit_strings:")
    for (metric, lim), c in metric_limit.most_common():
        print(f"  count={c} metric={metric} limit={lim}")
    print(f"gemini_concrete_model_names_in_body: {dict(body_model_names)}")

    gem_rows = [r for r in rows if r["provider"] == "gemini"]
    succ_models = Counter(r.get("model") for r in gem_rows if r["error"] is None)
    print(f"gemini_model_field_on_successful_rows: {dict(succ_models)}")

    hourly_all_m = Counter()
    hourly_429_m = Counter()
    for r in gem_rows:
        h, _ = pdt_hour_and_date(r["ts"])
        hourly_all_m[h] += 1
        if r["error"] == "http_429":
            hourly_429_m[h] += 1
    print("\ngemini_hourly_429_rate_PDT (hour: rate | 429s / n):")
    hourly_series_gem = []
    for h in range(24):
        n = hourly_all_m[h]
        rate = hourly_429_m[h] / n if n else None
        hourly_series_gem.append({"hour": h, "n": n,
                                  "n_429": hourly_429_m[h],
                                  "rate": round(rate, 4) if rate is not None else None})
        print(f"  {h:02d}: rate={rate:.4f} | {hourly_429_m[h]}/{n}" if n
              else f"  {h:02d}: no rows")

    daily_all_m = Counter()
    daily_429_m = Counter()
    for r in gem_rows:
        _, d = pdt_hour_and_date(r["ts"])
        daily_all_m[d] += 1
        if r["error"] == "http_429":
            daily_429_m[d] += 1
    print("\ngemini_per_PDT_day_429_rate:")
    for d in sorted(daily_all_m):
        print(f"  {d}: rate={daily_429_m[d]/daily_all_m[d]:.4f} | {daily_429_m[d]}/{daily_all_m[d]}")

    # ---------- 5. Gemini headers ----------
    print("\n== GEMINI 429 error_headers ==")
    ghdr = [r.get("error_headers") for r in m429 if r.get("error_headers")]
    print(f"gemini_429_rows_with_nonnull_headers: {len(ghdr)} (of {len(m429)})")
    ra = Counter(str(h.get("retry-after")) for h in ghdr)
    print(f"gemini_retry-after_distinct: {dict(ra)}")
    if not ghdr:
        print(f"gemini_retry_in_seconds_from_body: {dict(retry_vals)}")

    # ---------- 6. MISTRAL ----------
    print("\n== MISTRAL 429 (single row) ==")
    mist429 = [r for r in rows if r["provider"] == "mistral" and r["error"] == "http_429"]
    print(f"mistral_429_rows_total: {len(mist429)}")
    for r in mist429:
        print(f"  ts_iso: {r['ts_iso']}")
        body = (r.get("error_body") or "")[:200]
        print(f"  error_body_verbatim_200: {body!r}")
        print(f"  error_headers: {json.dumps(r.get('error_headers'))}")
        print(f"  http_status: {r.get('http_status')} total_ms: {r.get('total_ms')}")

    # ---------- sidecar JSON ----------
    daily_groq = {d: {"n": daily_all[d], "n_429": daily_429[d],
                      "rate": round(daily_429[d] / daily_all[d], 4)}
                  for d in sorted(daily_all)}
    daily_gem = {d: {"n": daily_all_m[d], "n_429": daily_429_m[d],
                     "rate": round(daily_429_m[d] / daily_all_m[d], 4)}
                 for d in sorted(daily_all_m)}
    mist_rows = [r for r in rows if r["provider"] == "mistral"]
    daily_all_x = Counter()
    daily_429_x = Counter()
    for r in mist_rows:
        _, d = pdt_hour_and_date(r["ts"])
        daily_all_x[d] += 1
        if r["error"] == "http_429":
            daily_429_x[d] += 1
    hourly_all_x = Counter()
    hourly_429_x = Counter()
    for r in mist_rows:
        h, _ = pdt_hour_and_date(r["ts"])
        hourly_all_x[h] += 1
        if r["error"] == "http_429":
            hourly_429_x[h] += 1
    hourly_series_mist = [
        {"hour": h, "n": hourly_all_x[h], "n_429": hourly_429_x[h],
         "rate": round(hourly_429_x[h] / hourly_all_x[h], 4) if hourly_all_x[h] else None}
        for h in range(24)]
    sidecar = {
        "hourly_429_rate_PDT": {
            "groq": hourly_series_groq,
            "gemini": hourly_series_gem,
            "mistral": hourly_series_mist,
        },
        "per_PDT_day_429_rate": {
            "groq": daily_groq,
            "gemini": daily_gem,
            "mistral": {d: {"n": daily_all_x[d], "n_429": daily_429_x[d],
                            "rate": round(daily_429_x[d] / daily_all_x[d], 4)}
                        for d in sorted(daily_all_x)},
        },
        "groq_daily_token_burn_utc": burn_series,
        "note": "hours are PDT (UTC-7); days are PDT calendar days for rates, UTC for burn",
    }
    with open("/home/hatch/workspace/llm-perf-probe/paper/fig_numbers_429.json", "w") as f:
        json.dump(sidecar, f, indent=2)
    print("\n== SIDECAR == saved fig_numbers_429.json")


if __name__ == "__main__":
    main()
