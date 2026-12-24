#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ollama Prometheus Exporter for local LLM monitoring.

Exposes /metrics on :9114 by polling Ollama /api/tags, /api/ps and running a
periodic streaming probe to measure first-token latency and end-to-end latency.
Standard library only; designed to run on the Windows host where Ollama uses GPU.
"""

import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
LISTEN_PORT = int(os.environ.get("EXPORTER_PORT", "9114"))
PROBE_MODEL = os.environ.get("PROBE_MODEL", "qwen3:8b")
PROBE_INTERVAL = int(os.environ.get("PROBE_INTERVAL", "60"))
POLL_INTERVAL = int(os.environ.get("POLL_INTERVAL", "15"))

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

STATE = {
    "ollama_up": 0,
    "ollama_models_total": 0,
    "ollama_loaded_models": 0,
    "ollama_model_size_bytes": {},
    "ollama_model_vram_bytes": {},
    "ollama_model_context_length": {},
    "ollama_probe_success": 0,
    "ollama_probe_first_token_seconds": 0.0,
    "ollama_probe_total_seconds": 0.0,
    "ollama_probe_eval_tokens": 0,
    "ollama_probe_tokens_per_second": 0.0,
    "ollama_probe_last_success_timestamp": 0,
    "ollama_scrape_errors_total": 0,
    "ollama_start_timestamp": int(time.time()),
}


def get_json(path, timeout=5):
    with opener.open(OLLAMA_URL + path, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def poll_state():
    try:
        tags = get_json("/api/tags")
        STATE["ollama_up"] = 1
        models = tags.get("models", [])
        STATE["ollama_models_total"] = len(models)
        STATE["ollama_model_size_bytes"] = {
            m["name"]: int(m.get("size", 0)) for m in models
        }
    except Exception:
        STATE["ollama_up"] = 0
        STATE["ollama_scrape_errors_total"] += 1

    try:
        ps = get_json("/api/ps")
        loaded = ps.get("models", [])
        STATE["ollama_loaded_models"] = len(loaded)
        STATE["ollama_model_vram_bytes"] = {
            m["name"]: int(m.get("size_vram", 0)) for m in loaded
        }
        STATE["ollama_model_context_length"] = {
            m["name"]: int(m.get("context_length", 0)) for m in loaded
        }
    except Exception:
        STATE["ollama_loaded_models"] = 0
        STATE["ollama_scrape_errors_total"] += 1


def run_probe():
    """Streaming probe: first token and full response latency."""
    payload = {
        "model": PROBE_MODEL,
        "think": False,
        "messages": [
            {"role": "system", "content": "仅回复一个字：OK"},
            {"role": "user", "content": "健康检查"},
        ],
        "stream": True,
        "options": {"num_ctx": 1024, "num_predict": 16, "temperature": 0},
    }
    req = urllib.request.Request(
        OLLAMA_URL + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.time()
    first = None
    eval_count = 0
    eval_duration = 0
    try:
        with opener.open(req, timeout=90) as r:
            for line in r:
                if not line.strip():
                    continue
                d = json.loads(line)
                if d.get("message", {}).get("content") and first is None:
                    first = time.time() - t0
                if d.get("done"):
                    eval_count = int(d.get("eval_count", 0))
                    eval_duration = int(d.get("eval_duration", 0))
        total = time.time() - t0
        STATE["ollama_probe_success"] = 1
        STATE["ollama_probe_first_token_seconds"] = round(first or total, 4)
        STATE["ollama_probe_total_seconds"] = round(total, 4)
        STATE["ollama_probe_eval_tokens"] = eval_count
        STATE["ollama_probe_tokens_per_second"] = (
            round(eval_count / (eval_duration / 1e9), 2) if eval_duration > 0 else 0.0
        )
        STATE["ollama_probe_last_success_timestamp"] = int(time.time())
    except Exception:
        STATE["ollama_probe_success"] = 0
        STATE["ollama_scrape_errors_total"] += 1


def label(name):
    return '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'


def render_metrics():
    lines = [
        "# HELP ollama_up Ollama API reachable (1 up / 0 down).",
        "# TYPE ollama_up gauge",
        f"ollama_up {STATE['ollama_up']}",
        "# HELP ollama_models_total Number of installed Ollama models.",
        "# TYPE ollama_models_total gauge",
        f"ollama_models_total {STATE['ollama_models_total']}",
        "# HELP ollama_loaded_models Number of models currently loaded in memory.",
        "# TYPE ollama_loaded_models gauge",
        f"ollama_loaded_models {STATE['ollama_loaded_models']}",
        "# HELP ollama_model_size_bytes Installed model size in bytes.",
        "# TYPE ollama_model_size_bytes gauge",
    ]
    for name, size in STATE["ollama_model_size_bytes"].items():
        lines.append(f"ollama_model_size_bytes{{model={label(name)}}} {size}")
    lines += [
        "# HELP ollama_model_vram_bytes Loaded model VRAM usage in bytes.",
        "# TYPE ollama_model_vram_bytes gauge",
    ]
    for name, size in STATE["ollama_model_vram_bytes"].items():
        lines.append(f"ollama_model_vram_bytes{{model={label(name)}}} {size}")
    lines += [
        "# HELP ollama_model_context_length Loaded model context length.",
        "# TYPE ollama_model_context_length gauge",
    ]
    for name, ctx in STATE["ollama_model_context_length"].items():
        lines.append(f"ollama_model_context_length{{model={label(name)}}} {ctx}")
    lines += [
        "# HELP ollama_probe_success Last streaming probe succeeded (1/0).",
        "# TYPE ollama_probe_success gauge",
        f"ollama_probe_success {STATE['ollama_probe_success']}",
        "# HELP ollama_probe_first_token_seconds First-token latency of last probe.",
        "# TYPE ollama_probe_first_token_seconds gauge",
        f"ollama_probe_first_token_seconds {STATE['ollama_probe_first_token_seconds']}",
        "# HELP ollama_probe_total_seconds Full response latency of last probe.",
        "# TYPE ollama_probe_total_seconds gauge",
        f"ollama_probe_total_seconds {STATE['ollama_probe_total_seconds']}",
        "# HELP ollama_probe_eval_tokens Generated tokens in last probe.",
        "# TYPE ollama_probe_eval_tokens gauge",
        f"ollama_probe_eval_tokens {STATE['ollama_probe_eval_tokens']}",
        "# HELP ollama_probe_tokens_per_second Generation speed of last probe.",
        "# TYPE ollama_probe_tokens_per_second gauge",
        f"ollama_probe_tokens_per_second {STATE['ollama_probe_tokens_per_second']}",
        "# HELP ollama_probe_last_success_timestamp Unix timestamp of last successful probe.",
        "# TYPE ollama_probe_last_success_timestamp gauge",
        f"ollama_probe_last_success_timestamp {STATE['ollama_probe_last_success_timestamp']}",
        "# HELP ollama_scrape_errors_total Total collector errors since start.",
        "# TYPE ollama_scrape_errors_total counter",
        f"ollama_scrape_errors_total {STATE['ollama_scrape_errors_total']}",
        "# HELP ollama_exporter_start_timestamp Exporter start unix timestamp.",
        "# TYPE ollama_exporter_start_timestamp gauge",
        f"ollama_exporter_start_timestamp {STATE['ollama_start_timestamp']}",
        "",
    ]
    return "\n".join(lines).encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/metrics", "/"):
            body = render_metrics()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/health":
            body = json.dumps({"status": "ok", "ollama_up": STATE["ollama_up"]}).encode()
            self.send_response(200 if STATE["ollama_up"] else 503)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, fmt, *args):
        return


def collector_loop():
    n = 0
    while True:
        poll_state()
        if n % max(1, PROBE_INTERVAL // POLL_INTERVAL) == 0:
            run_probe()
        n += 1
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    poll_state()
    threading.Thread(target=collector_loop, daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", LISTEN_PORT), Handler)
    print(f"ollama-exporter listening on :{LISTEN_PORT}, upstream={OLLAMA_URL}, probe_model={PROBE_MODEL}", flush=True)
    server.serve_forever()
