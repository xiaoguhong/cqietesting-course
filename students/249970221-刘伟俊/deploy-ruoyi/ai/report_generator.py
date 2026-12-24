#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate a local-LLM operations inspection report from live metrics.

Default model: qwen3:8b (replaces the qwen2.5:7b-instruct default in the plan).
Uses Ollama /api/chat with think=false and streaming to measure first-token latency.
"""

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.environ.get("REPORT_MODEL", "qwen3:8b")
OUT_DIR = Path(__file__).resolve().parent / "reports"


def get_json(url, timeout=8):
    with opener.open(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def prom(query):
    url = "http://127.0.0.1:9090/api/v1/query?query=" + urllib.parse.quote(query)
    try:
        d = get_json(url)
        return d.get("data", {}).get("result", [])
    except Exception:
        return []


def scalar(query, default="0"):
    r = prom(query)
    return r[0]["value"][1] if r else default


def collect_facts():
    facts = {}
    try:
        targets = prom("up")[0] if False else get_json("http://127.0.0.1:9090/api/v1/targets")["data"]["activeTargets"]
        facts["prom_targets_up"] = sum(1 for t in targets if t["health"] == "up")
        facts["prom_targets_total"] = len(targets)
    except Exception:
        facts["prom_targets_up"] = 0
        facts["prom_targets_total"] = 0
    try:
        alerts = get_json("http://127.0.0.1:9093/api/v2/alerts")
        facts["firing_alerts"] = sum(1 for a in alerts if a.get("status", {}).get("state") == "active")
    except Exception:
        facts["firing_alerts"] = 0
    facts["jvm_gc_pause_avg_ms"] = round(
        float(scalar("sum(jvm_gc_pause_seconds_sum)"))
        / max(1.0, float(scalar("sum(jvm_gc_pause_seconds_count)")))
        * 1000, 2
    )
    facts["jvm_heap_used_mb"] = round(float(scalar("sum(jvm_memory_bytes_used{area=\"heap\"})")) / 1048576, 1)
    facts["node_cpu_pct"] = round(100 - float(scalar("avg(rate(node_cpu_seconds_total{mode=\"idle\"}[5m]))*100", "0")), 1)
    facts["node_mem_pct"] = round((1 - float(scalar("node_memory_MemAvailable_bytes", "1")) / max(1.0, float(scalar("node_memory_MemTotal_bytes", "1")))) * 100, 1)
    try:
        facts["ollama_up"] = get_json("http://127.0.0.1:9114/health")["ollama_up"]
    except Exception:
        try:
            get_json("http://127.0.0.1:11434/api/tags", timeout=3)
            facts["ollama_up"] = 1
        except Exception:
            facts["ollama_up"] = 0
    return facts


SYSTEM_PROMPT = (
    "你是 RuoYi-Cloud 实训环境的运维报告书撰写助手。只依据提供的实机指标生成简明中文巡检报告书，"
    "包含：一、总体结论；二、关键指标；三、风险与建议。禁止编造未提供的数据，"
    "不出现虚构人名，不超过 350 字，使用 Markdown 格式。"
)


def generate(facts, model=MODEL, think=False):
    user_prompt = (
        "请基于以下实机采集数据生成运维巡检报告书：\n"
        + json.dumps(facts, ensure_ascii=False, indent=2)
        + "\n生成时间：" + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    payload = {
        "model": model,
        "think": think,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "stream": True,
        "options": {"num_ctx": 1024, "temperature": 0.2, "top_p": 0.9},
    }
    req = urllib.request.Request(
        OLLAMA_URL + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.time()
    first = None
    chunks = []
    with opener.open(req, timeout=180) as r:
        for line in r:
            if not line.strip():
                continue
            d = json.loads(line)
            if d.get("message", {}).get("content"):
                if first is None:
                    first = time.time() - t0
                chunks.append(d["message"]["content"])
            if d.get("done"):
                total = time.time() - t0
                tokens = d.get("eval_count", 0)
    text = "".join(chunks).strip()
    if text.startswith("```"):
        text = "\n".join(text.splitlines()[1:])
    if text.endswith("```"):
        text = "\n".join(text.splitlines()[:-1])
    return {
        "text": text.strip(),
        "model": model,
        "first_token_s": round(first or 0, 3),
        "total_s": round(total, 3),
        "tokens": tokens,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    facts = collect_facts()
    res = generate(facts, args.model, args.think)
    header = (
        f"# RuoYi-Cloud 运维巡检报告书（本地大模型生成）\n\n"
        f"- 生成模型：`{res['model']}`（Ollama 本地推理，非外部 API）\n"
        f"- 首字延迟：{res['first_token_s']} s；完整耗时：{res['total_s']} s；生成 token：{res['tokens']}\n"
        f"- 数据来源：Prometheus / AlertManager / Ollama Exporter 实机采集\n\n"
    )
    body = header + "---\n\n" + res["text"] + "\n\n---\n\n## 附：实机采集指标\n\n```json\n" + json.dumps(facts, ensure_ascii=False, indent=2) + "\n```\n"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(args.out) if args.out else OUT_DIR / (datetime.now().strftime("%Y-%m-%d") + "-巡检报告书.md")
    out.write_text(body, encoding="utf-8")
    print(f"MODEL={res['model']} FIRST_TOKEN_S={res['first_token_s']} TOTAL_S={res['total_s']} TOKENS={res['tokens']}")
    print(f"OUT={out}")
    print("---REPORT---")
    print(res["text"])


if __name__ == "__main__":
    main()
