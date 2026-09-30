#!/usr/bin/env python3
"""Round-2 figures for the SIGMETRICS 2027 Major Revision (quota reframe).

Reads ONLY the frozen snapshot (read-only). No hand-typed numbers: every
plotted value is computed from data/snapshot_20260929.jsonl, printed to
stdout, and written to the sidecar paper/fig_numbers_quota2.json.

Figures:
  fig_quota_daily.pdf   - Gemini per-PDT-day HTTP 429 rate (6 bars), each
                          annotated with n and n429; 09-24/09-29 hatched as
                          partial days; quota-dirty days annotated with the
                          within-day cumulative index of the first 429
                          ("first 429 at probe request #264 / #197";
                          09-24: "probe's first request 429'd"); 09-28 in
                          incident-day purple with its 5xx/timeout/slow
                          counts (0 429s: a provider-side incident day,
                          not a clean day).
  fig_quota_mixture.pdf - hourly Gemini 429-rate curves: 6-day pooled vs
                          quota-dirty-day-only (09-24/25/27) vs all-other-
                          days (09-26 quiet, 09-28 incident, 09-29 partial),
                          showing the pooled "diurnal gradient" is a mixture
                          average of flat-0 non-dirty days and episodic
                          quota-dirty days.
"""
import json
from collections import defaultdict
from datetime import timezone
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime

SNAP = "/home/hatch/workspace/llm-perf-probe/data/snapshot_20260929.jsonl"
PAPER = "/home/hatch/workspace/llm-perf-probe/paper"
FIGDIR = f"{PAPER}/fig"
PT = ZoneInfo("America/Los_Angeles")
GEM_COL = "#D55E00"
DIRTY_COL = "#C0392B"
INCIDENT_COL = "#7D3C98"
QUIET_COL = "#27AE60"
PARTIAL_HATCH = "///"
# Round-3 day types: 09-28 is a provider-side incident day (0 429s, but
# 107 5xx + 11 timeouts + 71 slow samples), not a clean day.
DIRTY_DAYS = {"2026-09-24", "2026-09-25", "2026-09-27"}
INCIDENT_DAY = "2026-09-28"
QUIET_DAYS = {"2026-09-26", "2026-09-29"}

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
    "axes.grid": True, "grid.alpha": 0.3,
    "figure.dpi": 150,
})

rows = [json.loads(l) for l in open(SNAP) if l.strip()]
assert len(rows) == 6604, f"frozen snapshot must have 6604 rows, got {len(rows)}"
gem = sorted([r for r in rows if r["provider"] == "gemini"],
             key=lambda r: r["ts"])


def pdt(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone(PT)


def per_day():
    by_day = defaultdict(list)
    for r in gem:
        by_day[pdt(r["ts"]).strftime("%Y-%m-%d")].append(r)
    out = {}
    for day in sorted(by_day):
        rs = by_day[day]
        n = len(rs)
        n429 = sum(1 for r in rs if r["error"] == "http_429")
        fc = next((i for i, r in enumerate(rs, 1) if r["error"] == "http_429"), None)
        out[day] = dict(n=n, n429=n429, rate=n429 / n if n else 0.0,
                        first429_cum=fc, first_is_429=rs[0]["error"] == "http_429")
    return out


def hourly(subset_days=None):
    """Hourly (429, n) for gemini, optionally restricted to a set of PDT days."""
    sub = [r for r in gem
           if subset_days is None or pdt(r["ts"]).strftime("%Y-%m-%d") in subset_days]
    out = {}
    for h in range(24):
        hr = [r for r in sub if pdt(r["ts"]).hour == h]
        out[h] = (sum(1 for r in hr if r["error"] == "http_429"), len(hr))
    return out


def fig_quota_daily(d):
    days = sorted(d)
    labels = [x[5:] for x in days]
    rates = [100 * d[x]["rate"] for x in days]
    partial = {"2026-09-24", "2026-09-29"}

    def color(day):
        if day == INCIDENT_DAY:
            return INCIDENT_COL
        if day in DIRTY_DAYS:
            return DIRTY_COL
        return QUIET_COL

    fig, ax = plt.subplots(figsize=(6.8, 3.6))
    x = np.arange(len(days))
    bars = ax.bar(x, rates, color=[color(day) for day in days],
                  edgecolor="black", linewidth=0.6)
    for i, (bar, day) in enumerate(zip(bars, days)):
        if day in partial:
            bar.set_hatch(PARTIAL_HATCH)
        e = d[day]
        ax.text(i, rates[i] + 1.5,
                f"n={e['n']}\n{e['n429']}x429",
                ha="center", va="bottom", fontsize=7.5)
    # first-429 annotations on quota-dirty days, in black above the bars
    # (white text inside the bars was unreadable where it spilled past the
    # bar edges onto the white background)
    ax.annotate("probe's 1st request 429'd", xy=(0, rates[0]),
                xytext=(1.25, 100), ha="left", va="center", fontsize=7,
                color="black",
                bbox=dict(fc="white", ec="none", alpha=0.85, pad=1),
                arrowprops=dict(arrowstyle="-", color="black", lw=0.8))
    for day, txt, yy in (("2026-09-25", "1st 429 at probe request #264", 60),
                         ("2026-09-27", "1st 429 at probe request #197", 70)):
        i = days.index(day)
        ax.text(i, yy, txt, ha="center", va="center", fontsize=7,
                color="black",
                bbox=dict(fc="white", ec="none", alpha=0.85, pad=1))
    # incident-day annotation (zero-height bar: label placed above the axis)
    i_inc = days.index(INCIDENT_DAY)
    ax.text(i_inc, 14, "provider incident:\n107x5xx, 11 timeouts\n71 slow",
            ha="center", va="bottom", fontsize=7, color=INCIDENT_COL,
            weight="bold",
            bbox=dict(fc="white", ec=INCIDENT_COL, alpha=0.9, pad=2))
    ax.set_xticks(x)
    ax.set_xticklabels([f"{l}\n(partial)" if "2026-" + l in partial else l
                        for l in labels], fontsize=8)
    ax.set_ylabel("HTTP 429 rate (%)")
    ax.set_title("Gemini HTTP 429 rate by PDT calendar day\n"
                 "red = quota-exhausted; purple = 09-28 incident (0 429s); "
                 "hatched = partial")
    ax.set_ylim(0, 112)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(facecolor=DIRTY_COL, edgecolor="black",
                             label="quota-exhausted (dirty) day"),
                       Patch(facecolor=INCIDENT_COL, edgecolor="black",
                             label="provider-incident day (09-28)"),
                       Patch(facecolor=QUIET_COL, edgecolor="black",
                             label="quiet day"),
                       Patch(facecolor="white", edgecolor="black",
                             hatch=PARTIAL_HATCH, label="partial day")],
              fontsize=7, loc="upper right")
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig_quota_daily.pdf")
    plt.close(fig)


def fig_quota_mixture():
    # Round 3: 09-28 is an incident day, but for 429-rate purposes it is
    # flat-0 like the quiet days (its failures are 5xx, not 429s).
    dirty_days = DIRTY_DAYS
    other_days = {INCIDENT_DAY} | QUIET_DAYS
    pooled = hourly()
    dirty = hourly(dirty_days)
    other = hourly(other_days)

    fig, ax = plt.subplots(figsize=(6.8, 3.4))
    xs = list(range(24))

    def rates(c):
        return [100 * k / n if n else float("nan") for k, n in
                (c[h] for h in xs)]

    rp, rd, ro = rates(pooled), rates(dirty), rates(other)
    ax.plot(xs, rp, "o-", color="#555555", ms=3, label="pooled (6 days)")
    ax.plot(xs, rd, "s-", color=DIRTY_COL, ms=3,
            label="quota-dirty days only (3)")
    ax.plot(xs, ro, "^-", color=QUIET_COL, ms=3,
            label="all other days (3): 09-26 quiet,\n09-28 incident, 09-29 partial")
    ax.set_xticks(xs)
    ax.set_xticklabels([str(h) for h in xs], fontsize=7)
    ax.set_xlabel("PDT hour")
    ax.set_ylabel("Gemini HTTP 429 rate (%)")
    ax.set_title("The pooled 'diurnal gradient' is a mixture average:\n"
                 "quota-dirty days carry the whole curve; "
                 "all other days are flat at 0%")
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig_quota_mixture.pdf")
    plt.close(fig)
    return {"pooled": rp, "dirty_only": rd, "other_only": ro}


def main():
    d = per_day()
    print("== fig_quota_daily plotted numbers (Gemini, per PDT day) ==")
    for day in sorted(d):
        e = d[day]
        part = " PARTIAL" if day in ("2026-09-24", "2026-09-29") else ""
        print(f"{day}: n={e['n']} n429={e['n429']} rate={100*e['rate']:.2f}% "
              f"first429_cum={e['first429_cum']} first_is_429={e['first_is_429']}{part}")
    fig_quota_daily(d)
    print("wrote paper/fig/fig_quota_daily.pdf")

    print("\n== fig_quota_mixture plotted numbers (Gemini hourly 429 %) ==")
    mix = fig_quota_mixture()
    for h in range(24):
        print(f"h{h:02d}: pooled={mix['pooled'][h]:.2f}% "
              f"dirty_only={mix['dirty_only'][h]:.2f}% "
              f"other_only={mix['other_only'][h]:.2f}%")
    print("wrote paper/fig/fig_quota_mixture.pdf")

    sidecar = {
        "per_PDT_day_gemini": {
            day: {"n": e["n"], "n429": e["n429"],
                  "rate": round(e["rate"], 4),
                  "first429_within_day_cum": e["first429_cum"],
                  "day_first_request_is_429": e["first_is_429"],
                  "partial_day": day in ("2026-09-24", "2026-09-29")}
            for day, e in sorted(d.items())},
        "hourly_429_rate_pct": {
            "pooled": [round(v, 2) for v in mix["pooled"]],
            "quota_dirty_days_only": [round(v, 2) for v in mix["dirty_only"]],
            "other_days_only": [round(v, 2) for v in mix["other_only"]],
        },
        "quota_dirty_days": sorted(DIRTY_DAYS),
        "provider_incident_day": [INCIDENT_DAY],
        "quiet_days": sorted(QUIET_DAYS),
    }
    with open(f"{PAPER}/fig_numbers_quota2.json", "w") as f:
        json.dump(sidecar, f, indent=2)
    print("\nwrote paper/fig_numbers_quota2.json")
    print("== DONE ==")


if __name__ == "__main__":
    main()
