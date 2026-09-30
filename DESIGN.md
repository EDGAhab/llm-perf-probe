# LLM 推理 API 性能测量：设计文档

目标会议：SIGMETRICS 2027（abstract 2026-10-02，全文 2026-10-09）

## 研究问题

从客户端视角测量免费 tier LLM 推理 API 的性能变异性：

1. TTFT（首 token 时间）与 token 间延迟的分布形态，尾部有多肥？
2. 是否存在昼夜/周规律（noisy-neighbor 负载的指纹）？
3. 推理模型（Groq gpt-oss-20b）的 reasoning token 对可见延迟的贡献有多大？
4. 错误率与限流行为（429/5xx 的频率、时段聚集性）？
5. 跨 provider 对比：同档小模型在延迟、chunk 粒度、尾延迟上的差异？

## 方法

- 固定探针：`probe.py`，对 Groq / Gemini / Mistral 各发一个固定短 prompt
  （temperature=0，要求输出约 30 词的固定句子），`stream=true`，SSE 逐 chunk
  计时。
- 记录字段：unix 时间戳、provider、model、http_status、ttft_any_ms
  （首个任意 token，含 reasoning）、ttft_ms（首个可见 content token）、
  total_ms、content chunk 到达时间序列（算 ITL 用）、prompt/completion tokens、
  finish_reason、error 分类（timeout / http_429 / http_5xx / 其他）。
- 认证：dynamic credential surrogates（skills/groq、gemini、mistral），
  key 永不打印、记日志或落盘。
- 传输细节：
  - Groq 走 OpenAI 兼容 `/chat/completions`（api.groq.com，需浏览器 UA）。
  - Mistral 走 OpenAI 兼容 `/chat/completions`（api.mistral.ai，需浏览器 UA）。
  - Gemini 走原生 `:streamGenerateContent`（custom.gemini2 的 placement 是
    `x-goog-api-key`，OpenAI 兼容端点不接受该头，实测返回 400）。

## 采样频率：为什么是 3 分钟

- 3 分钟一轮 = 每天每家 480 个样本，足以画出平滑的按小时延迟曲线
  （分辨昼夜规律），14 天约 6000+ 样本/家（保守按 4000+ 规划，扣除 429 缺口）。
- 每家每小时仅 20 次请求，远低于免费 tier 限流线，不会污染测量本身，
  也不会干扰同一台机器上 FileDrawerBench 的 Groq worker。
- 轮内三家顺序错开 3-6 秒，整轮起点加 0-20 秒 jitter，避免与固定
  cron 网格或其他任务的节拍对齐。
- 429/5xx 只记录 error 行、不硬重试：限流本身就是研究对象之一。

## 初步观察（2026-09-24 smoke test，已验证非偶然现象需纵向确认）

- Groq gpt-oss-20b：reasoning token 先行（~500 个 reasoning chunk），可见
  内容延迟约 1.1s，是三家里"可见 TTFT"最慢的。
- Gemini flash-lite：3 个大 chunk 一次吐完，chunk 粒度最粗。
- Mistral ministral-3b：31 个小 chunk，TTFT 约 0.46s，最快。

## 局限性（论文必须如实披露）

1. 免费 tier 观测：反映的是免费用户体验到的端到端性能，不能外推到付费 tier。
2. 单地域客户端（本机，美国西海岸）：延迟含固定网络基线，跨地域结论需另行测量。
3. 模型固定为三家指定的小模型；结论不必然推广到旗舰模型。
4. 429 缺口非随机（配额耗尽时段聚集），做昼夜分析时需做缺失机制说明。
5. 客户端时钟计时：TTFT 含 TLS/DNS 开销，已记录 t_first_line_ms 供分解参考。

## 数据

`data/probe.jsonl`，一行一个样本。cron `sigmetrics-llm-perf-probe` 每 3 分钟跑一轮。
