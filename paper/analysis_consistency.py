#!/usr/bin/env python3
"""A11 consistency reconciliation for the SIGMETRICS 2027 major revision.

Reads the FROZEN snapshot (read-only, never modified) and prints every
number needed to decide the rewrite of the connection-share / tail /
429-rate sections. Every value below is computed from
~/workspace/llm-perf-probe/data/snapshot_20260929.jsonl.

Definitions:
  success    = row['error'] is None AND row['ttft_ms'] is not None
  new-schema = row has non-null dns_ms (3,462 rows per the paper)
  conn_setup = dns_ms + tcp_ms + tls_ms (rows with a null component excluded,
               counted separately)
  slow       = ttft_ms > 10000 (10 s)
"""

import json
import statistics

SNAP = '/home/hatch/workspace/llm-perf-probe/data/snapshot_20260929.jsonl'
TEX = '/home/hatch/workspace/llm-perf-probe/paper/paper.tex'


def load():
    with open(SNAP, encoding='utf-8') as f:
        return [json.loads(line) for line in f]


def is_success(r):
    return r.get('error') is None and r.get('ttft_ms') is not None


def is_new(r):
    return r.get('dns_ms') is not None


def conn(r):
    """conn_setup in ms, or None if any component is missing."""
    parts = [r.get('dns_ms'), r.get('tcp_ms'), r.get('tls_ms')]
    if any(p is None for p in parts):
        return None
    return parts[0] + parts[1] + parts[2]


def share_stats(conns, ttfts):
    """Return (median_of_ratios, ratio_of_medians) as fractions."""
    ratios = [c / t for c, t in zip(conns, ttfts)]
    return statistics.median(ratios), statistics.median(conns) / statistics.median(ttfts)


rows = load()
print('=' * 72)
print('BASICS + A11.3 per-provider counts')
print('=' * 72)
print('TOTAL_ROWS =', len(rows))
print('NEW_SCHEMA_ROWS =', sum(1 for r in rows if is_new(r)))
print('EDGE: error None but ttft None =',
      sum(1 for r in rows if r.get('error') is None and r.get('ttft_ms') is None))
print('EDGE: error non-None but ttft non-None =',
      sum(1 for r in rows if r.get('error') is not None and r.get('ttft_ms') is not None))
print('EDGE: error None and ttft_ms == 0 =',
      sum(1 for r in rows if r.get('error') is None and r.get('ttft_ms') == 0))

all_errs = {}
for r in rows:
    all_errs[r.get('error')] = all_errs.get(r.get('error'), 0) + 1
print('ERROR_VALUE_COUNTS =', all_errs)
print()
for p in ['groq', 'gemini', 'mistral']:
    pr = [r for r in rows if r['provider'] == p]
    tot = len(pr)
    suc = sum(1 for r in pr if is_success(r))
    e429 = sum(1 for r in pr if r.get('error') == 'http_429')
    tout = sum(1 for r in pr if r.get('error') == 'timeout')
    other = sum(1 for r in pr if r.get('error') not in (None, 'http_429', 'timeout'))
    assert suc + e429 + tout + other == tot, f'count mismatch for {p}'
    other_kinds = {}
    for r in pr:
        e = r.get('error')
        if e not in (None, 'http_429', 'timeout'):
            other_kinds[e] = other_kinds.get(e, 0) + 1
    print(f'{p}: total={tot} success={suc} http_429={e429} timeout={tout} '
          f'other_error={other} {other_kinds}')
    print(f'  -> success {100*suc/tot:.1f}% | 429 {100*e429/tot:.1f}% | '
          f'timeout {100*tout/tot:.1f}% | other {100*other/tot:.1f}%')

print()
print('Median visible TTFT (ms) over ALL successful rows, per provider (intro cross-check):')
for p in ['groq', 'gemini', 'mistral']:
    tt = sorted(r['ttft_ms'] for r in rows if r['provider'] == p and is_success(r))
    print(f'  {p}: n={len(tt)} median={statistics.median(tt):.1f}')

print()
print('=' * 72)
print('A11.1: gemini slow samples, new-schema + success + ttft_ms > 10000')
print('=' * 72)
gem_slow = [r for r in rows
            if is_new(r) and r['provider'] == 'gemini' and is_success(r)
            and r['ttft_ms'] > 10000]
print('GEMINI_NEW_SUCCESS_SLOW_N =', len(gem_slow))
null_conn = [r for r in gem_slow if conn(r) is None]
print('GEMINI_SLOW_NULL_CONN_COMPONENTS =', len(null_conn))
ok = [r for r in gem_slow if conn(r) is not None]
conns = [conn(r) for r in ok]
ttfts = [r['ttft_ms'] for r in ok]
print('GEMINI_SLOW_MEDIAN_CONN_MS =', f'{statistics.median(conns):.4f}')
print('GEMINI_SLOW_MEDIAN_TTFT_MS =', f'{statistics.median(ttfts):.4f}')
print('GEMINI_SLOW_MAX_TTFT_MS =', f'{max(ttfts):.1f}')
mor, rom = share_stats(conns, ttfts)
print('GEMINI_SLOW_MEDIAN_OF_RATIOS_PCT =', f'{100*mor:.4f}')
print('GEMINI_SLOW_RATIO_OF_MEDIANS_PCT =', f'{100*rom:.4f}')

print()
print('=' * 72)
print('A11.2: candidate connection-share formulas per provider')
print('(population: new-schema + success; plus slow-only variants)')
print('=' * 72)
for p in ['groq', 'gemini', 'mistral']:
    pr = [r for r in rows if is_new(r) and r['provider'] == p and is_success(r)]
    okp = [r for r in pr if conn(r) is not None]
    conns = [conn(r) for r in okp]
    ttfts = [r['ttft_ms'] for r in okp]
    mor, rom = share_stats(conns, ttfts)
    print(f'{p}: n_new_success={len(pr)} conn_null_excluded={len(pr)-len(okp)}')
    print(f'  median(conn_setup)_ms = {statistics.median(conns):.2f}')
    print(f'  median(ttft)_ms = {statistics.median(ttfts):.2f}')
    print(f'  RATIO_OF_MEDIANS_PCT = {100*rom:.4f}')
    print(f'  MEDIAN_OF_RATIOS_PCT = {100*mor:.4f}')
    slow = [r for r in okp if r['ttft_ms'] > 10000]
    if slow:
        sc = [conn(r) for r in slow]
        st = [r['ttft_ms'] for r in slow]
        smor, srom = share_stats(sc, st)
        print(f'  slow-only n={len(slow)}: '
              f'MEDIAN_OF_RATIOS_PCT={100*smor:.4f} '
              f'RATIO_OF_MEDIANS_PCT={100*srom:.4f}')

print()
print('=' * 72)
print('A11.4: paper.tex line numbers for quoted sentences')
print('=' * 72)
lines = open(TEX, encoding='utf-8').read().splitlines()
patterns = ['21:00--23:00', '10:00--23:00', 'slow samples are over four',
            '11.9', '20.3', '0.7', 'median share', 'Mistral refused exactly',
            '28--48', '0\\% overnight']
seen = set()
for pat in patterns:
    for i, l in enumerate(lines):
        if pat in l and (i + 1) not in seen:
            seen.add(i + 1)
print('TARGET LINES =', sorted(seen))
for i in sorted(seen):
    lo = max(0, i - 1 - 2)
    hi = min(len(lines), i + 2)
    print(f'--- lines {lo+1}-{hi} (target {i}) ---')
    for j in range(lo, hi):
        mark = '>>>' if j + 1 == i else '   '
        print(f'{mark} {j+1:3d}: {lines[j]}')
