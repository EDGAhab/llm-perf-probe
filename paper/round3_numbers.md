# Round 3 numbers — SIGMETRICS 2027 submission #286

All numbers computed by `paper/analysis_round3.py` (run: `python3 paper/analysis_round3.py`).
Source of truth: frozen snapshot `data/snapshot_20260929.jsonl` (6,604 rows, read-only);
cross-experiment logs read-only. Time convention: PDT = America/Los_Angeles (UTC-7).
Nothing hand-typed. T1 independently re-derived (not copied from round-2 outputs).

## T1 — Gemini per-PDT-day table (independent recomputation) — ALL PASS

口径： success = error is None；slow = 成功且 ttft_ms > 10000；日按 PDT 自然日分箱。
函数：`main()` T1 段。

| PDT day | total | ok | 429 | 5xx | timeout | slow>10s | verdict |
|---|---|---|---|---|---|---|---|
| 2026-09-24 | 66 | 7 | 59 | 0 | 0 | 0 | PASS |
| 2026-09-25 | 480 | 264 | 207 | 8 | 1 | 40 | PASS |
| 2026-09-26 | 480 | 479 | 0 | 0 | 1 | 11 | PASS |
| 2026-09-27 | 471 | 214 | 254 | 0 | 3 | 20 | PASS |
| 2026-09-28 | 472 | 354 | 0 | 107 | 11 | 71 | PASS |
| 2026-09-29 | 234 | 229 | 0 | 5 | 0 | 9 | PASS |

- 全程 5xx 合计 = 120（期望 120）PASS；超时合计 = 16（期望 16）PASS。
- 超时口径验证：16 条 error='timeout'，total_ms 全部在 90,194–90,501 ms（约 90 s client timeout），http_status=None。

## T2a — 09-28 事故时间结构

口径：同 T1；按 PDT 小时分箱。函数：`main()` T2a 段。

- 上午 00–11 点：请求 236 / 成功 135 / 5xx 90 / 超时 11 → **PASS**（与期望 236/135/90/11 完全一致；429=0）。
- 小时表（PDT）：00h 3慢/0 5xx；05h 6慢/5 5xx/6超时；06h 0慢/19 5xx/1超时；07h 0慢/19 5xx/1超时；08h 0慢/20 5xx；09h 1慢/19 5xx；10h 8慢/8 5xx/2超时；11h 10慢/0 5xx/1超时；12h 14慢/4 5xx；13h 8慢/6 5xx；14h 9慢/6 5xx；其余小时慢≤4、5xx≤1。
- 5xx 高峰小时：08（20）、06（19）、07（19）；慢尾高峰小时：12（14）、11（10）、14（9）。
- Pearson（小时 5xx 数，小时慢数）= −0.068 ≈ 0 → **两峰不重合**：5xx 风暴（05–10h）先于慢尾事件（10–14h），是前后相继的两个事件，不是同一个坏小时。

## T2b — Groq 09-26 分箱核查

口径：同 T1 成功/429 定义；分别按 PDT 自然日与 UTC 自然日分箱。函数：`main()` T2b 段。

- PDT 日 2026-09-26：n=480，成功=357，429=123，429率=25.62%。
- UTC 日 2026-09-26：n=480，成功=331，429=149，429率=31.04%。
- **331 的来源**：UTC 日分箱的成功数；正文把 UTC 分箱的成功数（331）与 PDT 分箱的 429 率（25.6%）和分母（480）混用了。
- 正确口径（全文统一用 PDT）：成功数应为 **357**（25.62%×480=122.9 个 429 → 480−123=357）。若坚持 UTC 口径，则 429 率应为 31.04% 而非 25.6%。

## T2c — 配额窗口语义

口径：按 PDT 小时统计 429 率 = 当小时 429 数 / 当小时总请求数。函数：`main()` T2c 段。

- Groq（全程，6 天）：小时 429 率最小 27.50%（h12）、最大 48.15%（h19），**从未达到 100%** → 任何小时都没被锁死。
- Gemini 脏日（09-24/25/27）13–23h 时段：小时 429 率 87.50%–97.56%，**从未 100%** → 门控是漏的，不是 deny-all。09-25 脏段（13:10–23:58 PDT）217 个请求中有 10 个穿插成功（4.6%）。
- 脏日 429 **没有在午夜前自行停止**：三天最后 429 分别在 23:58、23:58、23:56 PDT；恢复发生在约 00:00–00:02 PDT（09-26 00:02 起连续成功）。
- 结论：预算包络按 PDT 自然日重置（午夜边界证据），但**拒绝机制本身更像滚动窗口/令牌桶而非固定时点硬门**（Groq 从不锁死、Gemini 脏时段漏 87–97% 且有穿插成功）。

## T2d — 共同消费者算术对齐

函数：`main()` T2d 段。日志只读。

**09-24（PDT）：**
- judge pilot（`llm-judge-selfpref/data/`）：20 gemini generations + 78 gemini judgments = **98**（期望 98 ✓），PDT 01:24–01:53（任务写 01:24–02:02，实际 gemini 请求止于 01:53）。
- filedrawer（`filedrawer/runs/gemini/raw_predictions.jsonl`，ts < 探针启动）：**400**（期望 400 ✓），PDT 02:01–02:43。
- 合计 98+400=**498** vs 配额 500 → **缺口 2，诚实保留**（可能重试/未记录流量），不硬凑。429 响应体原文确认配额指标：`generate_content_free_tier_requests, limit: 500`。

**09-25（PDT）：**
- specbench 两日志共 235 行（期望 235 ✓），但模型混合：**gemini 45 / groq 35 / mistral 155** → "specbench gemini 调用数 235" 的期望是错的，实际 gemini 行数 45，sum(attempts)≈75 次 API 调用。
- 时间戳对齐：45 个 gemini 行中 37 行在探针首个 429（13:10:58 PDT，累计第 264 个）之前，8 行在之后（PDT 11:35–14:21）→ **并非都在首个 429 之前**。
- specbench 自己的 37 个 429：**33 个 groq（openai/gpt-oss-20b）+ 4 个 gemini**，不是 37 个 gemini。specbench 首个 429（groq）11:39:41 PDT，早于探针首个 429；specbench 首个 gemini 429 在 13:32:30 PDT，晚于探针。
- 修正算术：探针墙前 263 + specbench gemini 墙前约 42 attempts ≈ 305 ≪ 500 → "235+264≈499" 不成立（235 用错了）。共享压力证据仍在（specbench 自己 11:39 起吃 429），但近 500 求和不成立。
- specbench 37 个 429 是否计入 RPD 配额：**不可判断**——被拒绝的请求是否消耗日配额是服务端策略，客户端日志不可见；如实记为未知。

**09-27（PDT）：**
- filedrawer gemini **300**（期望 300 ✓），PDT 09:34–10:55；探针首个 429 在 10:04:45 PDT，累计第 197 个（期望 197 ✓）。
- 时间戳对齐：300 个 filedrawer 行中 279 行在探针首个 429 之前，21 行在之后。墙前合计：279 + 196 = 475 vs 500（朴素 300+197=497 略高估）。

## T2e — 429 响应体覆盖率

口径：冻结快照内 error='http_429' 且 error_body 非空的行数。函数：`main()` T2e 段。

- Groq：**433/797**（期望 433/797 ✓）
- Gemini：**254/520**（期望 254/520 ✓）
- Mistral：1/1（附带）

## T2f — Kaplan–Meier（16 超时按 ~90s 右删失）

口径：总体 = gemini 成功 1547（事件时间=total_ms）+ 16 超时（删失时间=total_ms≈90.2–90.5s）；429/5xx 为拒绝非时延观测，不纳入。函数：`main()` T2f 段。

- KM p50 = 1,113 ms；p90 = 11,768 ms；p95 = 24,779 ms；**p99 无法点识别**（KM 估计的最大观测完成时间之后残余尾质量 1.02% > 1%）。
- 最大观测完成时间 82,679 ms；KM P(T>90s) = 0.0102。
- 实用点估计：1547 个成功的朴素经验 p99 = 46,645 ms（删去 16/1563 个超时带来的下偏可忽略）。
- 方法适用性：删失是**行政性删失**（固定 client timeout ~90.2–90.5s），删失时间 C 为常数、与潜在完成时间 T 独立 → 独立删失条件按设计成立，KM 对"若不超时则完成时间"分布有效。限制：90s 之后无任何观测，KM 看不到截断点之外的尾部，p99 点估计需参数尾部外推。

## T2g — Groq 设计缺陷算术

口径：冻结快照内 groq 成功行（1403 行，prompt_tokens/completion_tokens 均非空），prompt+completion。函数：`main()` T2g 段。

- 平均 token/请求 = **631.3**（prompt 均值 95.0 + completion 均值 536.3；期望 ~649，**轻微不符**，差约 2.7%，口径已列明）。
- 200,000 / 631.3 ≈ **316.8 请求/天** < 探针设计 480/天 → 设计超出 token 预算约 1.52 倍。结论不变（原 308/天是按 649 算的）。

## T2h — schema 慢率

口径：gemini 成功行；NEW = 含 dns_ms 键，OLD = 不含；slow = ttft_ms>10000；Wilson 95% CI（与 round-2 脚本同一公式）。函数：`main()` T2h 段。

- NEW：100/774 = **12.92%**，CI [10.74%, 15.47%]
- OLD：51/773 = **6.60%**，CI [5.05%, 8.57%]
- CI 不重叠 ✓（期望 12.9% vs 6.6% ✓）

## T2i — paper.tex 文本核查（只读）

函数：`main()` T2i 段。

- "honest" 出现 **11 次**：L7（LaTeX 注释 `%%`）、L50、L112、L144、L368、L386、L563、L581、L699、L726、L728。
- "our earlier headline"：**L46**（期望约 46 ✓）
- "short-lived dynamic surrogates"：**L844**（期望约 844 ✓）
- "registered finding"：**L50、L149**
