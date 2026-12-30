"""本地 HTTP 拦截代理：把出站请求先经 SSRF 校验再转发。

实现流程（每个请求）：

    收到请求
      → 提取目标 URL
      → ssrf_guard.is_safe_url(url)
          ├─ 不安全 → 返回 403（拦截，不回源）
          └─ 安全   → urllib 转发目标，回传响应

用途：作为沙箱出站的「守门人」，所有外联必须经过它，
从应用层兜底拦截 SSRF / 私有地址访问，与 pf 的网络层拦截形成纵深防御。
"""

from __future__ import annotations

import http.server
import socketserver
import urllib.request
from urllib.parse import urlparse

from runtime.network.ssrf_guard import is_safe_url

LISTEN_HOST = "127.0.0.1"   # 只监听本地回环，绝不对外暴露
LISTEN_PORT = 8080


class GuardHandler(http.server.BaseHTTPRequestHandler):
    """处理代理请求：先校验，再转发。"""

    def do_GET(self) -> None:  # noqa: N802 - http.server 固定命名
        self._handle()

    def do_POST(self) -> None:  # noqa: N802
        self._handle()

    def _handle(self) -> None:
        # 目标 URL 由路径拼接而来（形如 /http://example.com/...）
        target = self.path.lstrip("/")
        parsed = urlparse(target)
        if not parsed.scheme:
            self._respond(400, b"missing scheme; use /http://host/path")
            return

        # 核心：SSRF 校验
        decision = is_safe_url(target)
        if not decision.allowed:
            self._respond(403, f"blocked by ssrf_guard: {decision.reason}".encode())
            return

        # 通过校验 → 转发
        try:
            with urllib.request.urlopen(target, timeout=5) as resp:
                body = resp.read()
                self._respond(resp.status, body)
        except Exception as exc:  # 网络异常统一返回 502
            self._respond(502, f"upstream error: {exc}".encode())

    def _respond(self, code: int, body: bytes) -> None:
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:  # 静默默认访问日志
        pass


def serve(port: int = LISTEN_PORT) -> None:
    """启动拦截代理（阻塞）。"""
    with socketserver.TCPServer((LISTEN_HOST, port), GuardHandler) as httpd:
        print(f"[proxy_guard] listening on http://{LISTEN_HOST}:{port}")
        httpd.serve_forever()


if __name__ == "__main__":
    serve()
