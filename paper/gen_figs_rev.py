#!/usr/bin/env python3
"""Revision figures for the SIGMETRICS 2027 Major Revision.

Reads only frozen inputs: data/snapshot_20260929.jsonl (6,604 rows) and the
figure-number sidecars produced by the analysis scripts. No hand-typed data.
Every plotted value is printed to stdout for cross-checking.

Figures:
  fig_gemini_hourly_tail.pdf  - NEW Fig. 5: hourly p90 TTFT + hourly >10s
                                fraction (Gemini), plus the 12h slow-rate
                                time series (fig_numbers_hourly_tail.json).
  fig_success_curve.pdf       - NEW: all-request P(first visible token <= t)
                                curves, 429/timeout counted as never-arriving
                                (fig_numbers_success_curve.json).
  fig_429_hourly.pdf          - updated hourly-429 heatmap (from
                                fig_numbers_429.json) + per-PDT-day 429-rate
                                panel showing the episodic-by-day pattern.
  fig_conn_breakdown.pdf      - regenerated: panel B text now uses the
                                median per-sample connection share 0.7%
                                (median-of-ratios), not ratio-of-medians.
"""
import json
import math
import statistics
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
PROVIDERS = ["groq", "gemini", "mistral"]
PCOL = {"groq": "#0072B2", "gemini": "#D55E00", "mistral": "#009E73"}
CCOL = ["#56B4E9", "#E69F00", "#CC79A7", "#999999"]
COMP_NAMES = ["DNS", "TCP", "TLS", "server+rest\n(TTFT - conn setup)"]

plt.rcParams.update({
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
    "axes.grid": True, "grid.alpha": 0.3,
    "figure.dpi": 150,
})

rows = [json.loads(l) for l in open(SNAP)]
assert len(rows) == 6604, f"frozen snapshot must have 6604 lines, got {len(rows)}"
succ = [r for r in rows if r["http_status"] == 200 and r["error"] is None]
new = [r for r in rows if r.get("dns_ms") is not None]
new_succ = [r for r in new if r["http_status"] == 200 and r["error"] is None]

report = {"n_rows": len(rows)}


def med(xs):
    return statistics.median(xs)


# ---------- NEW Fig. 5: Gemini hourly tail (p90 + slow fraction) + 12h series --
def fig_gemini_hourly_tail():
    side = json.load(open(f"{PAPER}/fig_numbers_hourly_tail.json"))
    hours = list(range(24))
    p90_s = [x / 1000.0 for x in side["hourly_p90_ms"]]
    slow_frac = side["hourly_slow_frac"]
    ns = side["hourly_n"]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.5, 5.2))

    # Panel A: bars = hourly >10s fraction; line = hourly p90 TTFT (s, log)
    b = ax1.bar(hours, [100 * f for f in slow_frac], color=PCOL["gemini"],
                alpha=0.7, label=">10 s fraction (%)")
    ax1.set_xlabel("PDT hour")
    ax1.set_ylabel(">10 s fraction of successful samples (%)", color=PCOL["gemini"])
    ax1.set_xticks(range(0, 24, 2))
    ax1.set_xlim(-0.6, 23.6)
    ax1.tick_params(axis="y", labelcolor=PCOL["gemini"])

    ax1r = ax1.twinx()
    ax1r.plot(hours, p90_s, color="black", marker="o", ms=4, lw=1.2,
              label="hourly p90 TTFT")
    ax1r.set_yscale("log")
    ax1r.set_ylabel("Hourly p90 visible TTFT (s, log scale)")
    ax1.set_title("(a) Gemini hourly tail: p90 TTFT and >10 s fraction "
                  "(successful samples)")

    # annotate worst hours with leader arrows, spread out so the labels
    # neither collide with each other nor get clipped at the top
    # (round-2 build had all three texts overlapping at the top spine)
    worst = sorted(range(24), key=lambda h: slow_frac[h], reverse=True)[:3]
    ax1.set_ylim(0, 50)
    xoff = [-2.2, 2.4, -2.2]
    yoff = [10, 13, 6.5]
    for k, h in enumerate(worst):
        ax1.annotate(f"{100 * slow_frac[h]:.1f}%\n{p90_s[h]:.1f}s",
                     xy=(h, 100 * slow_frac[h]),
                     xytext=(h + xoff[k], 100 * slow_frac[h] + yoff[k]),
                     ha="center", va="bottom", fontsize=7,
                     arrowprops=dict(arrowstyle="-", color="black", lw=0.8),
                     bbox=dict(fc="white", ec="none", alpha=0.85, pad=1))

    # Panel B: 12h slow-rate time series with Wilson 95% CI
    bins = side["bins_12h"]
    xs = list(range(len(bins)))
    y = [100 * b["slow_frac"] for b in bins]
    lo = [100 * b["ci_lo"] for b in bins]
    hi = [100 * b["ci_hi"] for b in bins]
    ax2.errorbar(xs, y,
                 yerr=[np.array(y) - np.array(lo), np.array(hi) - np.array(y)],
                 fmt="o-", color=PCOL["gemini"], ms=4, capsize=3,
                 label="slow fraction (Wilson 95% CI)")
    for i, b in enumerate(bins):
        ax2.text(i, y[i] + 0.9, f"{y[i]:.1f}%",
                 ha="center", va="bottom", fontsize=7)
    ax2.set_xticks(xs)
    ax2.set_xticklabels([b["bin_start_utc"][:13].replace("T", " ")
                         for b in bins], rotation=35, ha="right", fontsize=7)
    ax2.set_xlabel("12 h bin (UTC start)")
    ax2.set_ylabel(">10 s fraction (%)")
    ax2.set_title("(b) Gemini slow fraction in 12 h bins (successful samples)")
    # instrumentation change: derive position from snapshot (first conn-phase row)
    # relative to the 12h bins, not hard-coded
    import datetime as _dt
    first_new = min(r["ts"] for r in rows
                    if r.get("dns_ms") is not None)
    chg = _dt.datetime.fromtimestamp(first_new, tz=_dt.timezone.utc)
    # find which bin it falls in and the fractional position
    x_chg = None
    for i, b in enumerate(bins):
        bs = _dt.datetime.fromisoformat(
            b["bin_start_utc"].replace("Z", "+00:00"))
        be = bs + _dt.timedelta(hours=12)
        if bs <= chg < be:
            x_chg = i + (chg - bs).total_seconds() / (12 * 3600)
            break
    if x_chg is not None:
        ax2.axvline(x_chg, color="gray", ls="--", lw=1)
        # label sits right of the dashed line so the line does not run
        # through the text (round-2 build had them overlapping)
        ax2.text(x_chg + 0.12, ax2.get_ylim()[1] * 0.97,
                 "conn-phase instrumentation added",
                 ha="left", va="top", fontsize=7, color="gray",
                 bbox=dict(fc="white", ec="none", alpha=0.8, pad=1))

    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig_gemini_hourly_tail.pdf")
    plt.close(fig)

    report["fig_gemini_hourly_tail"] = {
        "worst_hours": [{"hour": h, "slow_frac_pct": round(100 * slow_frac[h], 2),
                         "p90_s": round(p90_s[h], 2), "n": ns[h]}
                        for h in worst],
        "bins_12h": [{"bin_start_utc": b["bin_start_utc"], "n": b["n"],
                      "slow_frac_pct": round(100 * b["slow_frac"], 2),
                      "ci": [round(100 * b["ci_lo"], 2), round(100 * b["ci_hi"], 2)]}
                     for b in bins],
    }


# ---------- NEW: all-request success curves ------------------------------------
def fig_success_curve():
    side = json.load(open(f"{PAPER}/fig_numbers_success_curve.json"))
    fig, ax = plt.subplots(figsize=(5.5, 3.6))
    keys = {}
    for p in PROVIDERS:
        t = np.array(side[p]["t_grid_s"])
        pr = np.array(side[p]["prob"])
        ax.plot(t, pr, marker="o", ms=3.5, color=PCOL[p], label=p)
        keys[p] = {str(tt): round(pp, 4)
                   for tt, pp in zip(side[p]["t_grid_s"], side[p]["prob"])}
    ax.set_xscale("log")
    ax.set_xlabel("t (s, log scale)")
    ax.set_ylabel("P(first visible token within t), over ALL requests")
    ax.set_title("All-request success curves "
                 "(429/timeout counted as never-arriving)")
    ax.set_xlim(0.45, 70)
    ax.set_ylim(0, 1.02)
    ax.legend(loc="lower right")
    # annotate the key t values quoted in the paper (from sidecar);
    # positions chosen so the text boxes stay inside the axes (t=10 s text
    # was clipped at the right edge in the round-2 build)
    ann = {}
    for p in PROVIDERS:
        d = {str(tt): round(pp, 4)
             for tt, pp in zip(side[p]["t_grid_s"], side[p]["prob"])}
        ann[p] = (d.get("2.0", d.get("2")), d.get("10.0", d.get("10")))
    t2 = " / ".join(f"{p} {ann[p][0]:.3f}" for p in PROVIDERS)
    t10 = " / ".join(f"{p} {ann[p][1]:.3f}" for p in PROVIDERS)
    ax.text(2.0, 0.50, f"t=2 s:  {t2}",
            fontsize=7.5, va="top",
            bbox=dict(fc="white", ec="none", alpha=0.85, pad=2))
    ax.text(2.2, 0.82, f"t=10 s: {t10}",
            fontsize=7.5, va="top",
            bbox=dict(fc="white", ec="none", alpha=0.85, pad=2))
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig_success_curve.pdf")
    plt.close(fig)
    report["fig_success_curve"] = keys


# ---------- Updated: hourly 429 heatmap + per-day episodic panel ---------------
def fig_429_hourly():
    side = json.load(open(f"{PAPER}/fig_numbers_429.json"))
    hourly = side["hourly_429_rate_PDT"]
    perday = side["per_PDT_day_429_rate"]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.5, 4.6),
                                   gridspec_kw={"height_ratios": [1.4, 1]})

    # Panel A: hourly heatmap (rates from sidecar, which came from snapshot)
    rate = np.array([[e["rate"] for e in hourly[p]] for p in PROVIDERS])
    overall = {p: sum(e["n_429"] for e in hourly[p]) / sum(e["n"] for e in hourly[p])
               for p in PROVIDERS}
    vmax = float(np.nanmax(rate))
    im = ax1.imshow(rate, aspect="auto", cmap="YlOrRd", vmin=0, vmax=vmax)
    ax1.set_yticks(range(3))
    ax1.set_yticklabels([f"{p}\n429 = {overall[p] * 100:.1f}%"
                         for p in PROVIDERS])
    ax1.set_xticks(range(24))
    ax1.set_xticklabels([str(h) for h in range(24)], fontsize=7)
    ax1.set_xlabel("PDT hour")
    ax1.set_title("(a) Hourly HTTP 429 rate per provider (PDT)")
    cbar = fig.colorbar(im, ax=ax1, shrink=0.95)
    cbar.set_label("429 rate", fontsize=8)

    # Panel B: per-PDT-day 429 rate: Gemini is episodic by day
    # derive day labels from sidecar (not hard-coded)
    days = sorted({d[5:] for p in PROVIDERS for d in perday[p].keys()})
    x = np.arange(len(days))
    w = 0.25
    perday_report = {}
    for i, p in enumerate(PROVIDERS):
        vals = [perday[p]["2026-" + d]["rate"] for d in days]
        ax2.bar(x + (i - 1) * w, [100 * v for v in vals], width=w,
                color=PCOL[p], label=p)
        perday_report[p] = {d: round(100 * v, 1)
                            for d, v in zip(days, vals)}
    # find zero-429 days for Gemini from the sidecar
    zero_days = [d for d in days
                 if perday["gemini"]["2026-" + d]["n_429"] == 0]
    ax2.set_xticks(x)
    ax2.set_xticklabels(days, fontsize=8)
    ax2.set_xlabel("PDT calendar day (2026-09)")
    ax2.set_ylabel("429 rate (%)")
    ax2.set_title("(b) Per-day 429 rate: Gemini is episodic by day "
                  f"(zero 429s on {', '.join(zero_days)})")
    ax2.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig_429_hourly.pdf")
    plt.close(fig)
    report["fig_429_hourly"] = {
        "overall_429_rate": {p: round(overall[p], 4) for p in PROVIDERS},
        "per_day_pct": perday_report,
    }


# ---------- Regenerated: connection breakdown, median-of-ratios 0.7% ------------
def conn_rows(sub):
    out = []
    for r in sub:
        if None in (r["dns_ms"], r["tcp_ms"], r["tls_ms"], r["ttft_ms"]):
            continue
        conn = r["dns_ms"] + r["tcp_ms"] + r["tls_ms"]
        out.append((r["dns_ms"], r["tcp_ms"], r["tls_ms"],
                    max(r["ttft_ms"] - conn, 0.0), r["ttft_ms"], conn))
    return out


def fig_conn_breakdown():
    from matplotlib.transforms import blended_transform_factory
    eps = 1e-2
    fig, axes = plt.subplots(2, 1, figsize=(5.5, 5.0))

    medsA = {}
    labelsA, compsA = [], []
    for p in PROVIDERS:
        rows_p = conn_rows([r for r in new_succ if r["provider"] == p])
        cmps = [med([x[i] for x in rows_p]) for i in range(4)]
        ttft_m = med([x[4] for x in rows_p])
        conn_m = med([x[5] for x in rows_p])
        med_share = med([x[5] / x[4] for x in rows_p])  # median-of-ratios
        compsA.append(cmps)
        medsA[p] = {"n": len(rows_p), "comps_ms": [round(c, 2) for c in cmps],
                    "median_ttft_ms": round(ttft_m, 1),
                    "median_conn_ms": round(conn_m, 1),
                    "median_per_sample_share": round(med_share, 4)}
        labelsA.append(p)

    ax = axes[0]
    for i, (lab, cmps) in enumerate(zip(labelsA, compsA)):
        left = eps
        for j, c in enumerate(cmps):
            ax.barh(i, max(c - (left if j == 0 else 0), eps), left=left,
                    height=0.55, color=CCOL[j],
                    label=COMP_NAMES[j] if i == 0 else None)
            left = max(left, eps) + c if j == 0 else left + c
    trans = blended_transform_factory(ax.transAxes, ax.transData)
    for i, p in enumerate(PROVIDERS):
        ax.text(0.99, i,
                f"conn med {medsA[p]['median_conn_ms']:.1f} ms /\n"
                f"median per-sample share "
                f"{medsA[p]['median_per_sample_share'] * 100:.1f}% "
                f"(n={medsA[p]['n']})",
                transform=trans, va="center", ha="right", fontsize=7.5,
                bbox=dict(fc="white", ec="none", alpha=0.85, pad=2))
    ax.set_yticks(range(3), labelsA)
    ax.set_xscale("log")
    ax.set_xlabel("Median component time (ms, log scale)")
    ax.set_title("Top: per-provider breakdown (new-schema successful samples)")
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.22),
              fontsize=7)

    # Panel B: Gemini slow samples (new-schema, successful, TTFT > 10 s)
    slow = conn_rows([r for r in new_succ
                      if r["provider"] == "gemini" and r["ttft_ms"] > 10000])
    nB = len(slow)
    cmpsB = [med([x[i] for x in slow]) for i in range(4)]
    ttft_mB = med([x[4] for x in slow])
    conn_mB = med([x[5] for x in slow])
    med_shareB = med([x[5] / x[4] for x in slow])  # median-of-ratios -> 0.7%
    ax = axes[1]
    left = eps
    for j, c in enumerate(cmpsB):
        ax.barh(0, max(c - (left if j == 0 else 0), eps), left=left,
                height=0.55, color=CCOL[j])
        left = max(left, eps) + c if j == 0 else left + c
    ax.set_yticks([0], ["gemini slow"])
    ax.set_xscale("log")
    ax.set_xlabel("Median component time (ms, log scale)")
    ax.set_title("Bottom: Gemini slow samples only (TTFT > 10 s)")
    transB = blended_transform_factory(ax.transAxes, ax.transData)
    ax.text(0.99, 0,
            f"conn med {conn_mB:.1f} ms;\nmedian per-sample share of TTFT "
            f"{med_shareB * 100:.1f}% (n={nB})",
            transform=transB, va="center", ha="right", fontsize=7.5,
            bbox=dict(fc="white", ec="none", alpha=0.85, pad=2))
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig_conn_breakdown.pdf")
    plt.close(fig)
    report["fig_conn_breakdown"] = {
        "panelA": medsA,
        "panelB_gemini_slow": {
            "n": nB, "comps_ms": [round(c, 2) for c in cmpsB],
            "median_ttft_ms": round(ttft_mB, 1),
            "median_conn_ms": round(conn_mB, 1),
            "median_per_sample_conn_share_pct": round(med_shareB * 100, 4),
        }}


fig_gemini_hourly_tail()
fig_success_curve()
fig_429_hourly()
fig_conn_breakdown()

print(json.dumps(report, indent=1))
