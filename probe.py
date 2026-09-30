#!/usr/bin/env python3
"""SIGMETRICS 2027 client-side LLM API performance probe.

One round: streams one fixed short prompt against Groq, Gemini and
Mistral and records per-request timing (TTFT, per-chunk arrivals), usage
counters, and error classes. Appends one JSON line per provider to
data/probe.jsonl.

Transports:
  - Groq / Mistral: OpenAI-compatible /chat/completions (SSE).
  - Gemini: native :streamGenerateContent (SSE), because the stored
    custom.gemini2 credential is placed as x-goog-api-key, which the
    OpenAI-compat endpoint does not accept.

Auth: dynamic credential surrogates only (see skills/groq|gemini|mistral).
No raw credential is ever printed, logged, or persisted.

Usage:
    probe.py                  # full round: all three providers, with jitter
    probe.py --provider groq  # smoke-test a single provider
    probe.py --no-jitter      # skip the startup jitter (for smoke tests)
"""

import argparse
import json
import os
import random
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, "/opt/hatch/skills/skill-creator/bin")
from dynamic_credentials import add_surrogate_to_request  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(HERE, "data", "probe.jsonl")

BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

# Fixed probe: short, deterministic (temperature 0), ~30 words out.
PROMPT = (
    "Describe a calm lake at dawn in exactly one sentence of about 30 words. "
    "Output only the sentence, nothing else."
)

PROVIDERS = {
    "groq": {
        "transport": "openai",
        "base": "https://api.groq.com/openai/v1",
        "credential": "custom.groq",
        "model": "openai/gpt-oss-20b",
        "browser_ua": True,
    },
    "gemini": {
        "transport": "gemini_native",
        "base": "https://generativelanguage.googleapis.com/v1beta",
        "credential": "custom.gemini2",
        "model": "gemini-flash-lite-latest",
        "browser_ua": False,
    },
    "mistral": {
        "transport": "openai",
        "base": "https://api.mistral.ai/v1",
        "credential": "custom.mistral",
        "model": "ministral-3b-latest",
        "browser_ua": True,
    },
}


def new_row(name, model):
    return {
        "ts": time.time(),
        "ts_iso": datetime.now(timezone.utc).isoformat(),
        "provider": name,
        "model": model,
        "http_status": None,
        "error": None,
        # 2026-09-27: 429/5xx diagnostics (quota-type forensics). None on success.
        "error_body": None,
        "error_headers": None,
        # 2026-09-27: connection-phase forensics. Separate lightweight
        # TCP+TLS handshake (no auth, no API request) run right before the
        # main probe, so slow TTFT can be attributed to connection setup
        # (client-side path) vs server-side first-byte latency. None on failure.
        "dns_ms": None,
        "tcp_ms": None,
        "tls_ms": None,
        "t_first_line_ms": None,
        # ttft_any_ms: first chunk carrying any token (incl. reasoning).
        # ttft_ms: first chunk carrying visible content.
        "ttft_any_ms": None,
        "ttft_ms": None,
        "total_ms": None,
        "chunk_times_ms": [],
        "n_content_chunks": 0,
        "n_reasoning_chunks": 0,
        "finish_reason": None,
        "prompt_tokens": None,
        "completion_tokens": None,
        "text_len": 0,
        "text_sample": None,
    }


def classify_http_error(code):
    if code == 429:
        return "http_429"
    if 500 <= code < 600:
        return "http_5xx"
    return f"http_{code}"


# Headers most likely to reveal quota type (per-minute vs per-day).
# Groq (OpenAI-compatible) uses x-ratelimit-*; Google uses Retry-After.
_ERROR_HEADER_KEYS = (
    "retry-after",
    "x-ratelimit-limit-requests", "x-ratelimit-remaining-requests",
    "x-ratelimit-reset-requests",
    "x-ratelimit-limit-tokens", "x-ratelimit-remaining-tokens",
    "x-ratelimit-reset-tokens",
)


def capture_http_error(row, e):
    """Record 429/5xx diagnostics for quota-type forensics.

    Called only from the HTTPError branches; never touches the success path.
    Body truncated to 800 chars. Never raises (must not break the round).
    """
    row["http_status"] = e.code
    row["error"] = classify_http_error(e.code)
    try:
        body = e.read()
    except Exception:
        body = b""
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="replace")
    row["error_body"] = (body or "")[:800] or None
    hdrs = {}
    try:
        if e.headers:
            for k in _ERROR_HEADER_KEYS:
                v = e.headers.get(k)
                if v is not None:
                    hdrs[k] = v
    except Exception:
        pass
    row["error_headers"] = hdrs or None


def _proxy_url():
    for k in ("https_proxy", "HTTPS_PROXY"):
        v = os.environ.get(k)
        if v:
            return v
    return None


def _measure_connect_direct(host, port, stage_timeout):
    """Bare TCP + TLS to the host (no proxy in environment)."""
    out = {"dns_ms": None, "tcp_ms": None, "tls_ms": None}
    t = time.monotonic()
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except Exception:
        return out
    out["dns_ms"] = round((time.monotonic() - t) * 1000.0, 1)
    if not infos:
        return out
    af, socktype, proto, _canon, sa = infos[0]
    sock = socket.socket(af, socktype, proto)
    try:
        sock.settimeout(stage_timeout)
        t = time.monotonic()
        try:
            sock.connect(sa)
        except Exception:
            return out
        out["tcp_ms"] = round((time.monotonic() - t) * 1000.0, 1)
        t = time.monotonic()
        try:
            ctx = ssl.create_default_context()
            tls = ctx.wrap_socket(sock, server_hostname=host)
            try:
                tls.settimeout(stage_timeout)
                tls.do_handshake()
                out["tls_ms"] = round((time.monotonic() - t) * 1000.0, 1)
            finally:
                try:
                    tls.close()
                except Exception:
                    pass
        except Exception:
            return out
    finally:
        try:
            sock.close()
        except Exception:
            pass
    return out


def _measure_connect_via_proxy(host, port, proxy_url, stage_timeout):
    """TCP + TLS to the host through the egress HTTP proxy.

    The sandbox routes all egress through an HTTP proxy, so a raw socket
    to the API host only reaches a local middlebox. The faithful
    connection-phase measurement here is: DNS+TCP to the proxy, HTTP
    CONNECT (the proxy dials the real host), then a TLS handshake through
    the tunnel, end-to-end with the real host (SNI set, cert verified).
    No HTTP request is ever sent to the API host: no auth, no quota use.
    """
    import base64
    out = {"dns_ms": None, "tcp_ms": None, "tls_ms": None}
    pu = urllib.request.urlparse(proxy_url)
    phost, pport = pu.hostname, pu.port or 3128
    pauth = None
    if pu.username:
        # Kept in memory only; never logged or persisted.
        pauth = base64.b64encode(
            ("%s:%s" % (pu.username, pu.password or "")).encode()).decode()
    t = time.monotonic()
    try:
        pinfos = socket.getaddrinfo(phost, pport, type=socket.SOCK_STREAM)
    except Exception:
        return out
    out["dns_ms"] = round((time.monotonic() - t) * 1000.0, 1)
    if not pinfos:
        return out
    af, socktype, proto, _canon, sa = pinfos[0]
    sock = socket.socket(af, socktype, proto)
    try:
        sock.settimeout(stage_timeout)
        t = time.monotonic()
        try:
            sock.connect(sa)
            lines = ["CONNECT %s:%d HTTP/1.1" % (host, port),
                     "Host: %s:%d" % (host, port)]
            if pauth:
                lines.append("Proxy-Authorization: Basic " + pauth)
            lines += ["", ""]
            sock.sendall("\r\n".join(lines).encode())
            resp = b""
            while b"\r\n\r\n" not in resp:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                resp += chunk
            status = resp.split(b"\r\n", 1)[0] if resp else b""
            if b" 200 " not in status:
                return out
        except Exception:
            return out
        # tcp_ms: time until a tunnel to the real host is established
        # (TCP to proxy + proxy dialing the host).
        out["tcp_ms"] = round((time.monotonic() - t) * 1000.0, 1)
        t = time.monotonic()
        try:
            ctx = ssl.create_default_context()
            tls = ctx.wrap_socket(sock, server_hostname=host)
            try:
                tls.settimeout(stage_timeout)
                tls.do_handshake()
                out["tls_ms"] = round((time.monotonic() - t) * 1000.0, 1)
            finally:
                try:
                    tls.close()
                except Exception:
                    pass
        except Exception:
            return out
    finally:
        try:
            sock.close()
        except Exception:
            pass
    return out


def measure_connect(host, port=443, stage_timeout=5.0):
    """Lightweight connection-phase timing for one API host.

    Records {"dns_ms","tcp_ms","tls_ms"} so a slow TTFT can be attributed
    to connection setup vs server-side first-byte latency. Uses the egress
    proxy when the environment defines one (HTTP CONNECT + TLS through the
    tunnel, end-to-end with the real host); otherwise a direct TCP+TLS
    handshake. No auth, no API request: just connect + handshake, then
    close. Never raises; failures are returned as None fields and the main
    probe round is never affected.
    """
    try:
        proxy = _proxy_url()
        if proxy:
            return _measure_connect_via_proxy(host, port, proxy,
                                              stage_timeout)
        return _measure_connect_direct(host, port, stage_timeout)
    except Exception:
        return {"dns_ms": None, "tcp_ms": None, "tls_ms": None}


def finalize(row, t0, text_parts):
    row["total_ms"] = round((time.monotonic() - t0) * 1000.0, 1)
    row["n_content_chunks"] = len(row["chunk_times_ms"])
    full_text = "".join(text_parts)
    row["text_len"] = len(full_text)
    row["text_sample"] = full_text[:160] if full_text else None
    return row


def sse_lines(resp):
    """Yield decoded payload strings of SSE data lines."""
    buf = b""
    for raw in resp:
        buf += raw
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            line = line.strip().decode("utf-8", errors="replace")
            if line.startswith("data:"):
                yield line[5:].strip()
    # trailing fragment without newline
    tail = buf.strip().decode("utf-8", errors="replace")
    if tail.startswith("data:"):
        yield tail[5:].strip()


def authed_request(url, credential, browser_ua=False):
    req = urllib.request.Request(url)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "text/event-stream")
    if browser_ua:
        # Cloudflare / bot protection on api.groq.com and api.mistral.ai
        # blocks non-browser User-Agents (looks like a credential failure).
        req.add_header("User-Agent", BROWSER_UA)
    host = urllib.request.urlparse(url).hostname
    add_surrogate_to_request(
        req, credential, entry_name="access_token", allowed_hosts=(host,))
    return req


def probe_openai(name, cfg):
    """OpenAI-compatible streaming probe (Groq, Mistral)."""
    row = new_row(name, cfg["model"])
    url = cfg["base"] + "/chat/completions"
    body = json.dumps({
        "model": cfg["model"],
        "messages": [{"role": "user", "content": PROMPT}],
        "temperature": 0,
        # gpt-oss-20b emits long reasoning traces before visible tokens;
        # a smaller budget truncates before content arrives.
        "max_tokens": 1024,
        "stream": True,
        "stream_options": {"include_usage": True},
    }).encode("utf-8")

    req = authed_request(url, cfg["credential"], cfg["browser_ua"])
    t0 = time.monotonic()
    text_parts = []
    try:
        with urllib.request.urlopen(req, data=body, timeout=90) as resp:
            row["http_status"] = resp.status
            for payload in sse_lines(resp):
                if payload == "[DONE]":
                    break
                now_ms = (time.monotonic() - t0) * 1000.0
                if row["t_first_line_ms"] is None:
                    row["t_first_line_ms"] = round(now_ms, 1)
                try:
                    chunk = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                usage = chunk.get("usage") or {}
                if usage:
                    row["prompt_tokens"] = usage.get("prompt_tokens")
                    row["completion_tokens"] = usage.get("completion_tokens")
                choices = chunk.get("choices") or []
                delta = (choices[0].get("delta") or {}) if choices else {}
                fr = (choices[0].get("finish_reason") or "") if choices else ""
                if fr:
                    row["finish_reason"] = fr
                if delta and row["ttft_any_ms"] is None:
                    row["ttft_any_ms"] = round(now_ms, 1)
                if delta.get("reasoning"):
                    row["n_reasoning_chunks"] += 1
                content = delta.get("content")
                if content:
                    if row["ttft_ms"] is None:
                        row["ttft_ms"] = round(now_ms, 1)
                    row["chunk_times_ms"].append(round(now_ms, 1))
                    text_parts.append(content)
    except urllib.error.HTTPError as e:
        capture_http_error(row, e)
    except TimeoutError:
        row["error"] = "timeout"
    except Exception as e:  # noqa: BLE001 - classify, don't crash the round
        row["error"] = f"exception:{type(e).__name__}"
    return finalize(row, t0, text_parts)


def probe_gemini_native(name, cfg):
    """Native Gemini streaming probe (x-goog-api-key placement)."""
    row = new_row(name, cfg["model"])
    url = (f"{cfg['base']}/models/{cfg['model']}"
           f":streamGenerateContent?alt=sse")
    body = json.dumps({
        "contents": [{"parts": [{"text": PROMPT}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 1024},
    }).encode("utf-8")

    req = authed_request(url, cfg["credential"], cfg["browser_ua"])
    t0 = time.monotonic()
    text_parts = []
    try:
        with urllib.request.urlopen(req, data=body, timeout=90) as resp:
            row["http_status"] = resp.status
            for payload in sse_lines(resp):
                now_ms = (time.monotonic() - t0) * 1000.0
                if row["t_first_line_ms"] is None:
                    row["t_first_line_ms"] = round(now_ms, 1)
                try:
                    chunk = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                um = chunk.get("usageMetadata") or {}
                if um:
                    row["prompt_tokens"] = um.get("promptTokenCount")
                    row["completion_tokens"] = um.get("candidatesTokenCount")
                cands = chunk.get("candidates") or []
                cand = cands[0] if cands else {}
                fr = cand.get("finishReason") or ""
                if fr:
                    row["finish_reason"] = fr
                parts = ((cand.get("content") or {}).get("parts")) or []
                texts = [p.get("text") or "" for p in parts]
                if any(texts) and row["ttft_any_ms"] is None:
                    row["ttft_any_ms"] = round(now_ms, 1)
                for t in texts:
                    if t:
                        if row["ttft_ms"] is None:
                            row["ttft_ms"] = round(now_ms, 1)
                        row["chunk_times_ms"].append(round(now_ms, 1))
                        text_parts.append(t)
    except urllib.error.HTTPError as e:
        capture_http_error(row, e)
    except TimeoutError:
        row["error"] = "timeout"
    except Exception as e:  # noqa: BLE001 - classify, don't crash the round
        row["error"] = f"exception:{type(e).__name__}"
    return finalize(row, t0, text_parts)


def probe_once(name, cfg):
    # Connection-phase diagnostic first: separate lightweight handshake,
    # independent of (and never interfering with) the main probe request.
    host = urllib.request.urlparse(cfg["base"]).hostname
    conn = measure_connect(host)
    if cfg["transport"] == "gemini_native":
        row = probe_gemini_native(name, cfg)
    else:
        row = probe_openai(name, cfg)
    row["dns_ms"] = conn["dns_ms"]
    row["tcp_ms"] = conn["tcp_ms"]
    row["tls_ms"] = conn["tls_ms"]
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=list(PROVIDERS),
                    help="probe only this provider (smoke test)")
    ap.add_argument("--no-jitter", action="store_true",
                    help="skip startup jitter")
    args = ap.parse_args()

    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    names = [args.provider] if args.provider else list(PROVIDERS)

    if not args.no_jitter:
        # +/-20s jitter so rounds don't align to a grid (and don't collide
        # with the FileDrawerBench worker's cadence on Groq).
        time.sleep(random.uniform(0, 20))

    rows = []
    for i, name in enumerate(names):
        if i > 0:
            time.sleep(random.uniform(3, 6))  # stagger providers in a round
        rows.append(probe_once(name, PROVIDERS[name]))

    with open(DATA_PATH, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Exit semantics: a round is successful when every expected provider has a
    # row on disk, including error rows (a 429/5xx is measurement data, not a
    # collection failure). Only fail when rows are missing entirely.
    ok = sum(1 for r in rows if r["error"] is None)
    print(f"round done: {ok}/{len(rows)} ok -> {DATA_PATH}")
    return 0 if len(rows) == len(names) else 1


if __name__ == "__main__":
    raise SystemExit(main())
