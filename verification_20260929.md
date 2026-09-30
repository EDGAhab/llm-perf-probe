# Verification — frozen snapshot 2026-09-29

- Snapshot file: `data/snapshot_20260929.jsonl` (6604 lines); regenerating the stats from the snapshot file must reproduce `stats_20260929.md` exactly.
- Per-provider record counts: {'gemini': 2203, 'mistral': 2201, 'groq': 2200}.
- Timestamps non-decreasing in file order: False.
- Duplicate (provider, ts) pairs: 0.
- Records with dns/tcp/tls timing: 3462 (52.4%).
- Successful samples with missing/negative ttft_ms: 0.
- Successful samples with ttft_ms < ttft_any_ms: 0 (reasoning gap cannot be negative; >0 would flag a timing bug).
- Freeze boundary: all records satisfy ts <= 1790707741; no records from after the freeze are included.
