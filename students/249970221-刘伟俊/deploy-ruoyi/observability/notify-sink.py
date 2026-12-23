#!/usr/bin/env python3
"""实训告警通知适配器：钉钉 Webhook 转换 + 本地 SMTP 接收端。

- HTTP 8060 /dingtalk : 接收 AlertManager webhook，转成钉钉 markdown 消息；
  若配置环境变量 DINGTALK_WEBHOOK 则转发真实机器人，否则本地落盘留证。
- HTTP 8060 /         : 浏览器查看已接收的钉钉/邮件通知。
- SMTP 1025           : 本地 SMTP 调试接收端，验证 AlertManager 邮件通道。
"""
import json
import os
import re
import socketserver
import threading
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
LOG = BASE / "notifications.log"
WEBHOOK = os.environ.get("DINGTALK_WEBHOOK", "").strip()
RECORDS = []


def record(channel, payload):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    item = {"time": ts, "channel": channel, "payload": payload}
    RECORDS.insert(0, item)
    del RECORDS[50:]
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"[{ts}][{channel}] {payload}\n")
    return item


def to_dingtalk_markdown(data):
    status = "已恢复" if data.get("status") == "resolved" else "触发"
    lines = [f"### [RuoYi-Cloud] 告警{status}", ""]
    for a in data.get("alerts", []):
        labels = a.get("labels", {})
        ann = a.get("annotations", {})
        lines.append(f"- **{labels.get('alertname', 'unknown')}** [{labels.get('severity', 'warning')}]")
        lines.append(f"  - {ann.get('summary', '')}")
        lines.append(f"  - {ann.get('description', '')}")
        lines.append(f"  - 实例: {labels.get('instance', '-')}")
    return "\n".join(lines)


class HttpHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        raw = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            return self._send(200, json.dumps({"status": "ok"}))
        ding = [x for x in RECORDS if x["channel"].startswith("dingtalk")]
        mail = [x for x in RECORDS if x["channel"] == "email"]

        def card(item, body=None):
            text = body if body is not None else item["payload"]
            text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            return (f"<div class='card'><div class='meta'>{item['time']} · {item['channel']}</div>"
                    f"<pre>{text}</pre></div>")

        def mail_summary(payload):
            keep = []
            for line in payload.splitlines():
                if line.startswith(("From:", "Subject:", "To:", "Date:", "Message-ID:")):
                    keep.append(line)
                if "[FIRING:1]" in line or "[RESOLVED]" in line:
                    keep.append(line[:220])
            return "\n".join(keep[:12]) if keep else payload[:400]

        ding_html = "".join(card(x) for x in ding[:4]) or "<div class='empty'>暂无钉钉通知</div>"
        mail_html = "".join(card(x, mail_summary(x["payload"])) for x in mail[:4]) or "<div class='empty'>暂无邮件通知</div>"
        html = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>RuoYi-Cloud 告警通知接收台</title><style>
body{font-family:ui-sans-serif,system-ui,"Microsoft YaHei",sans-serif;margin:0;background:#f5f7fa;color:#1f2937}
header{background:#1f2937;color:#fff;padding:14px 28px;font-size:19px;font-weight:600}
main{padding:16px 28px;display:grid;grid-template-columns:1fr 1fr;gap:18px}
h2{font-size:15px;margin:0 0 10px;color:#374151}.card{background:#fff;border:1px solid #e5e7eb;border-radius:8px;margin-bottom:12px;padding:10px 14px}
.meta{color:#6b7280;font-size:12px;margin-bottom:6px}pre{margin:0;white-space:pre-wrap;word-break:break-all;font-size:12px;line-height:1.5}
.empty{color:#6b7280;padding:20px;text-align:center;background:#fff;border:1px dashed #d1d5db;border-radius:8px}</style></head><body>
<header>RuoYi-Cloud 告警通知接收台（钉钉 / 邮件）</header><main>
<section><h2>钉钉机器人通知（markdown 消息体）</h2>""" + ding_html + """</section>
<section><h2>邮件通知（SMTP 原生）</h2>""" + mail_html + """</section>
</main></body></html>"""
        return self._send(200, html, "text/html; charset=utf-8")

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", "replace")
        if self.path == "/dingtalk":
            try:
                data = json.loads(raw)
            except Exception as exc:
                return self._send(400, json.dumps({"error": str(exc)}))
            md = to_dingtalk_markdown(data)
            dingtalk_body = json.dumps({"msgtype": "markdown", "markdown": {"title": "RuoYi-Cloud 告警", "text": md}}, ensure_ascii=False)
            if WEBHOOK:
                try:
                    req = urllib.request.Request(WEBHOOK, data=dingtalk_body.encode("utf-8"), headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        record("dingtalk-forward", f"HTTP {resp.status} | {md}")
                except Exception as exc:
                    record("dingtalk-forward-error", f"{exc} | {md}")
            else:
                record("dingtalk", md)
            return self._send(200, json.dumps({"errcode": 0, "errmsg": "ok"}))
        return self._send(404, json.dumps({"error": "not found"}))


class SmtpHandler(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(b"220 ruoyi-lab ESMTP notify-sink\r\n")
        in_data = False
        buf = []
        while True:
            line = self.rfile.readline()
            if not line:
                break
            text = line.decode("utf-8", "replace").rstrip("\r\n")
            if in_data:
                if text == ".":
                    in_data = False
                    record("email", "\n".join(buf))
                    buf = []
                    self.wfile.write(b"250 2.0.0 Ok: queued\r\n")
                else:
                    buf.append(text)
                continue
            cmd = text.split(" ", 1)[0].upper()
            if cmd in ("EHLO", "HELO"):
                self.wfile.write(b"250-ruoyi-lab\r\n250 SIZE 10485760\r\n")
            elif cmd in ("MAIL", "RCPT", "RSET", "NOOP"):
                self.wfile.write(b"250 2.0.0 Ok\r\n")
            elif cmd == "DATA":
                in_data = True
                self.wfile.write(b"354 End data with <CR><LF>.<CR><LF>\r\n")
            elif cmd == "QUIT":
                self.wfile.write(b"221 2.0.0 Bye\r\n")
                break
            else:
                self.wfile.write(b"502 5.5.2 Command not implemented\r\n")


class SmtpServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def load_history():
    if not LOG.exists():
        return
    cur = None
    pat = re.compile(r"^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]\[([^\]]+)\] ?(.*)$")
    for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines():
        m = pat.match(line)
        if m:
            cur = {"time": m.group(1), "channel": m.group(2), "payload": m.group(3)}
            RECORDS.insert(0, cur)
        elif cur is not None:
            cur["payload"] += "\n" + line
    del RECORDS[50:]


if __name__ == "__main__":
    load_history()
    http = ThreadingHTTPServer(("0.0.0.0", 8060), HttpHandler)
    smtp = SmtpServer(("0.0.0.0", 1025), SmtpHandler)
    threading.Thread(target=smtp.serve_forever, daemon=True).start()
    print("notify-sink: HTTP 8060 / SMTP 1025 ready", flush=True)
    http.serve_forever()
