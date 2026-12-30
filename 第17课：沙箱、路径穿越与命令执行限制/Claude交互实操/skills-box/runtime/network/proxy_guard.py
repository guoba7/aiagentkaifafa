"""网络层拦截代理示例：``http.server.BaseHTTPRequestHandler`` + SSRF 校验。

``GuardHandler`` 会拦截两类代理请求并统一调用 ``ssrf_guard.is_safe_url``：

1. ``CONNECT host:port``：把权威部（authority）还原为 ``https://host:port/`` 后校验；
2. 普通 HTTP 请求：优先使用绝对形式的请求目标（``GET http://host/path``）；
   若收到源站形式的 ``/path``，则结合 ``Host`` 请求头拼成 URL 再校验。

判定失败一律返回 ``403 Forbidden``。判定通过时，本实现选择**仅校验不转发**：
返回 ``501 Not Implemented`` 并附带 ``X-Proxy-Guard: allow-validation-only``，
明确说明目标已通过策略检查，但教学代理不会向任何上游发起连接。这样既满足
“拦截代理”的演示需求，又保证实验环境不产生任何外网或回环上游流量。

实例化方式使用随机端口，绝不硬编码 8080::

    server = create_proxy_server()          # 绑定 ('127.0.0.1', 随机空闲端口)
    host, port = server.server_address
    # 在后台线程中 server.serve_forever()，结束后 shutdown() + server_close()

``GuardHandler.resolver`` 默认为 ``None``（由 ``ssrf_guard`` 使用系统解析器）；
测试或课堂实验可继承 ``GuardHandler`` 并覆盖为本地模拟解析器，避免真实 DNS。
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional, Type

from runtime.network import ssrf_guard

__all__ = ["GuardHandler", "create_proxy_server"]

_ALLOWED_BIND_HOST = "127.0.0.1"


class GuardHandler(BaseHTTPRequestHandler):
    """带 SSRF 校验的 HTTP 代理请求处理器（仅校验，不转发）。"""

    server_version = "SkillsBoxGuard/1.0"
    protocol_version = "HTTP/1.1"

    # 可被子类覆盖：接收域名、返回 IP 字符串可迭代对象（用于本地模拟解析）。
    resolver = None  # type: Optional[ssrf_guard.Resolver]

    # 明确标记：本教学实现不向任何上游发起转发连接。
    forwarding_enabled = False

    def log_message(self, format, *args):  # noqa: A002 - 与基类签名保持一致
        """静默日志，避免测试与课堂输出被请求日志淹没。"""
        return

    # ---- 目标提取与校验 -------------------------------------------------

    @staticmethod
    def _connect_target_to_url(target: str) -> Optional[str]:
        """把 CONNECT 的 ``host:port`` 权威部转换为可交给 is_safe_url 的 URL。"""
        if not isinstance(target, str) or not target:
            return None
        if any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in target):
            return None
        # 只允许纯权威部，禁止路径、用户信息、查询、片段、反斜杠与协议前缀。
        if any(ch in target for ch in "/\\?#@") or "://" in target:
            return None
        return "https://{}/".format(target)

    def _http_target_to_url(self) -> Optional[str]:
        """从普通代理请求中提取待校验的完整 URL。"""
        target = self.path
        if not isinstance(target, str) or not target:
            return None
        if any(ord(ch) < 0x20 for ch in target):
            return None

        lowered = target.lower()
        if lowered.startswith("http://") or lowered.startswith("https://"):
            return target

        # 源站形式：/path + Host 请求头。
        if not target.startswith("/"):
            return None
        host_header = self.headers.get("Host")
        if not host_header:
            return None
        if any(ch.isspace() or ord(ch) < 0x20 for ch in host_header):
            return None
        if any(ch in host_header for ch in "/\\?#@"):
            return None
        return "http://{}{}".format(host_header, target)

    def _is_allowed(self, url: Optional[str]) -> bool:
        if not url:
            return False
        try:
            # 默认保持单参数调用，便于测试注入/替换 is_safe_url。
            if self.resolver is None:
                return bool(ssrf_guard.is_safe_url(url))
            return bool(ssrf_guard.is_safe_url(url, resolver=self.resolver))
        except Exception:
            return False

    # ---- 响应 -----------------------------------------------------------

    def _send_guard_response(
        self,
        status: int,
        decision: str,
        message: str,
        extra_headers=None,
    ) -> None:
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.send_header("X-Proxy-Guard", decision)
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass
        self.close_connection = True

    def _reject(self) -> None:
        self._send_guard_response(
            403,
            "deny",
            "403 Forbidden: target rejected by ssrf_guard\n",
        )

    def _allow_validation_only(self) -> None:
        self._send_guard_response(
            501,
            "allow-validation-only",
            "501 Not Implemented: target passed ssrf_guard; "
            "this teaching proxy is validation-only and does not forward traffic\n",
            extra_headers={"X-Proxy-Guard-Mode": "validation-only"},
        )

    # ---- 请求入口 -------------------------------------------------------

    def _handle_http(self) -> None:
        url = self._http_target_to_url()
        if not self._is_allowed(url):
            self._reject()
            return
        self._allow_validation_only()

    def do_CONNECT(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler 约定
        url = self._connect_target_to_url(self.path)
        if not self._is_allowed(url):
            self._reject()
            return
        self._allow_validation_only()


# 所有常见 HTTP 方法共用同一套校验逻辑，避免遗漏某个 do_* 造成绕过。
for _method_name in (
    "GET",
    "HEAD",
    "POST",
    "PUT",
    "DELETE",
    "PATCH",
    "OPTIONS",
    "TRACE",
):
    setattr(GuardHandler, "do_" + _method_name, GuardHandler._handle_http)


def create_proxy_server(
    host: str = _ALLOWED_BIND_HOST,
    port: int = 0,
    handler: Type[BaseHTTPRequestHandler] = GuardHandler,
) -> ThreadingHTTPServer:
    """创建只绑定回环地址的拦截代理服务器。

    ``port=0`` 时由操作系统分配随机空闲端口，调用方通过
    ``server.server_address`` 获取实际的 ``(host, port)``。仅允许绑定
    ``127.0.0.1``，传入其他地址会抛出 ``ValueError``。
    """
    if host != _ALLOWED_BIND_HOST:
        raise ValueError("proxy_guard 只允许绑定回环地址 127.0.0.1")
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("port 必须是 0-65535 的整数（0 表示随机端口）")
    return ThreadingHTTPServer((host, port), handler)
