#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI-assisted operations advisor backed by local Ollama.

Reads AlertManager firing alerts and Loki ERROR logs, asks the local model for a
summary, likely root causes and suggested actions based on the ops decision tree.
Only produces advice; never executes remediation automatically.
"""

import argparse
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.environ.get("OPS_MODEL", "qwen3:8b")

SYSTEM_PROMPT = (
    "你是 RuoYi-Cloud 运维辅助分析助手。依据告警与错误日志，按以下判断树输出："
    "1) 影响面一句话摘要；2) 疑似根因 Top3；3) 建议动作（仅建议，不自动执行）。"
    "判断树：底座(Nacos/MySQL/Redis)故障先恢复底座；单服务不可用先单服务重启；"
    "发布后异常按上一成功 tag 回滚；资源耗尽先降限额/限流，禁止重启 Docker 引擎；"
    "AI 区属弱依赖，故障不重启业务栈，降级转人工。"
    "只依据输入事实，不编造数据，不超过 300 字。"
)


def get_json(url, timeout=8):
    with opener.open(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def collect_context():
    ctx = {"alerts": [], "error_logs": []}
    try:
        for a in get_json("http://127.0.0.1:9093/api/v2/alerts"):
            ctx["alerts"].append({
                "name": a.get("labels", {}).get("alertname"),
                "severity": a.get("labels", {}).get("severity"),
                "summary": a.get("annotations", {}).get("summary"),
                "state": a.get("status", {}).get("state"),
            })
    except Exception:
        pass
    query = urllib.parse.quote('{job="ruoyi-cloud"} |= "ERROR"')
    try:
        d = get_json("http://127.0.0.1:3100/loki/api/v1/query?query=" + query + "&limit=8")
        for stream in d.get("data", {}).get("result", []):
            for ts, line in stream.get("values", []):
                ctx["error_logs"].append({
                    "container": stream.get("stream", {}).get("container"),
                    "line": line[:220],
                })
    except Exception:
        pass
    return ctx


def ask(ctx, model=MODEL):
    payload = {
        "model": model,
        "think": False,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(ctx, ensure_ascii=False, indent=2)},
        ],
        "stream": True,
        "options": {"num_ctx": 2048, "temperature": 0.2},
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
    return {"text": "".join(chunks), "first_token_s": round(first or 0, 3), "total_s": round(time.time() - t0, 3), "model": model}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    ctx = collect_context()
    res = ask(ctx, args.model)
    text = (
        "# AI 辅助运维分析（本地大模型）\n\n"
        f"- 模型：`{res['model']}`；首字延迟 {res['first_token_s']} s；完整耗时 {res['total_s']} s\n"
        f"- 采集时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        + res["text"] + "\n\n---\n\n## 输入上下文\n\n```json\n"
        + json.dumps(ctx, ensure_ascii=False, indent=2) + "\n```\n"
    )
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
    print(f"MODEL={res['model']} FIRST_TOKEN_S={res['first_token_s']} TOTAL_S={res['total_s']}")
    print("---ADVICE---")
    print(res["text"])


if __name__ == "__main__":
    main()
