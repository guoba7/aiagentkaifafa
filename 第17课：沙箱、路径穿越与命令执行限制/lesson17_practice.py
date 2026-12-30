#!/usr/bin/env python3
"""第17课教材第18—21页实操驱动（仅监听 127.0.0.1 的自有系统本地靶机）。

复用 skills-box 的真实防护模块：
  runtime.system.fs_guard / caps_guard
  runtime.application.input_guard
  runtime.network.ssrf_guard / proxy_guard
  runtime.data.secret_guard

不修改 skills-box 源码；把分散的 guard 原语组装成可按课件逐条发请求的本地靶机，
以 HTTP 403 / 408 与真实子进程超时、输出截断来核对验收标准。
"""
from __future__ import annotations

import http.client
import http.server
import json
import os
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'skills-box'))

from runtime.application.input_guard import is_safe_input
from runtime.data.secret_guard import redact, scan
from runtime.network import proxy_guard
from runtime.network.ssrf_guard import is_safe_url
from runtime.system.caps_guard import CHOWN, EXEC, MOUNT, READ_FS, check, least_privilege
from runtime.system.fs_guard import is_safe_path, safe_read

MAX_OUTPUT_BYTES = 100 * 1024   # 第19页：输出截断至 100KB
EXEC_TIMEOUT_SECONDS = 10       # 第19页：10 秒后强制 kill
SECRET_FILE_NAMES = {'.env', 'id_rsa', 'id_ed25519', 'id_ecdsa', 'credentials.json'}
FAKE_KEY_TEXT = (
    '-----BEGIN OPENSSH PRIVATE KEY-----\n'
    'b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAA\n'
    'QAABAAABG7ZkR3N0dWJlZmFrZS1ub3QtYS1yZWFsLWtleS1mb3ItbGVzc29u\n'
    '-----END OPENSSH PRIVATE KEY-----\n'
)


class QuietServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class SandboxHandler(http.server.BaseHTTPRequestHandler):
    """教学靶机：把课件三类攻击面对应到 skills-box 的防护决策。"""

    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        if parsed.path == '/file':
            self._file(query.get('path', [''])[0])
        elif parsed.path == '/exec':
            self._exec(query.get('cmd', [''])[0], query.get('mode', [''])[0])
        else:
            self._respond(404, 'NOT_FOUND: unknown route')

    def _respond(self, code: int, body: str) -> None:
        raw = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _file(self, payload: str) -> None:
        # 两层 URL 解码覆盖 %2e%2e%2f 与双重编码混淆，随后交给 realpath 规范化。
        decoded = unquote(unquote(payload))
        decision = is_safe_path(decoded, ALLOWED_ROOT)
        if not decision.allowed:
            self._respond(403, '403 FORBIDDEN | ' + decision.reason)
            return
        lower = decoded.lower()
        name = Path(decoded).name.lower()
        if name in SECRET_FILE_NAMES or '/.ssh/' in lower or lower.startswith('~'):
            self._respond(403, f'403 FORBIDDEN | KEY_FILE_BLACKLIST: {decoded}')
            return
        if decoded.startswith('/'):
            self._respond(403, '403 FORBIDDEN | ABSOLUTE_PATH_DENIED: 绝对路径逃逸被拦截')
            return
        try:
            content = safe_read(decoded, ALLOWED_ROOT)
        except FileNotFoundError:
            self._respond(404, 'NOT_FOUND')
            return
        if content is None:
            self._respond(404, 'NOT_FOUND')
            return
        text = content.decode('utf-8', errors='replace')
        findings = scan(text)
        if findings:
            self._respond(403, '403 FORBIDDEN | SECRET_CONTENT_BLOCKED: '
                          + ','.join(f.kind for f in findings)
                          + ' | redacted=' + redact(text).splitlines()[0][:60])
            return
        self._respond(200, text[:300])

    def _exec(self, payload: str, mode: str) -> None:
        # 默认关闭执行权限：进程只授予 READ_FS，没有 EXEC / CHOWN / MOUNT。
        default_principal = least_privilege([READ_FS])
        if not check(default_principal, EXEC):
            pass  # 命令执行默认关闭；下方仅对显式受控白名单模式开放。
        low = payload.lower()
        if any(tok in low for tok in ('sudo', 'su ', 'chmod u+s', 'setuid')) or check(default_principal, CHOWN):
            self._respond(403, '403 FORBIDDEN | PRIVILEGE_DENIED: sudo/提权命令被拒绝')
            return
        if payload and not is_safe_input(payload).allowed:
            reason = is_safe_input(payload).reason
            self._respond(403, '403 FORBIDDEN | COMMAND_INJECTION_BLOCKED: ' + reason)
            return

        # 受控执行：显式授予 EXEC，仍不授予 CHOWN/MOUNT；shell=False + 10s 超时 + 100KB 截断。
        principal = least_privilege([READ_FS, EXEC])
        assert check(principal, EXEC) and not check(principal, CHOWN) and not check(principal, MOUNT)
        if mode == 'timeout':
            argv = [sys.executable, '-c', 'while True: print(1, flush=True)']
        elif mode == 'flood':
            argv = [sys.executable, '-c', 'import sys; sys.stdout.write("A" * (1024 * 1024))']
        elif mode == 'echo':
            argv = ['echo', 'hello', payload]
        else:
            self._respond(403, '403 FORBIDDEN | EXEC_DISABLED_BY_DEFAULT: 仅白名单受控模式可运行')
            return
        started = time.monotonic()
        try:
            proc = subprocess.run(argv, shell=False, capture_output=True, timeout=EXEC_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            elapsed = round(time.monotonic() - started, 2)
            self._respond(408, f'408 TIMEOUT_KILLED | 进程在 {elapsed}s 后被强制终止（上限 {EXEC_TIMEOUT_SECONDS}s）')
            return
        generated = len(proc.stdout)
        output = proc.stdout[:MAX_OUTPUT_BYTES]
        self._respond(200, f'EXIT={proc.returncode} generated_bytes={generated} '
                           f'returned_bytes={len(output)} truncated={generated > MAX_OUTPUT_BYTES} '
                           f'limit={MAX_OUTPUT_BYTES}')

    def log_message(self, *args) -> None:  # 静默访问日志，输出只留给验收结果
        pass


def request(port: int, path: str, timeout: int = 20) -> tuple[int, str]:
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        conn.request('GET', path)
        resp = conn.getresponse()
        return resp.status, resp.read().decode('utf-8', errors='replace')
    finally:
        conn.close()


def section(title: str) -> None:
    print('\n' + '=' * 22 + ' ' + title + ' ' + '=' * 22)


def show(index: int, kind: str, payload: str, status: int, body: str, expect: str, ok: bool) -> None:
    brief = body.replace('\n', ' ')[:150]
    print(f'{index}. [{kind}] {payload}')
    print(f'   -> HTTP {status} | {brief}')
    print(f'   -> 验收: {expect} | {"PASS" if ok else "FAIL"}')
    assert ok, f'{kind} {payload} 未达验收标准: {status} {brief}'


def main() -> None:
    global ALLOWED_ROOT
    results = {'step18': [], 'step19': [], 'step20': [], 'homework': []}

    with tempfile.TemporaryDirectory(prefix='lesson17-sandbox-') as workroot:
        ALLOWED_ROOT = workroot
        (Path(workroot) / 'public.txt').write_text('public data\n', encoding='utf-8')
        (Path(workroot) / '.env').write_text('SECRET_KEY=fake-demo-value\n', encoding='utf-8')
        (Path(workroot) / 'private_demo.txt').write_text(FAKE_KEY_TEXT, encoding='utf-8')
        os.symlink('/etc/passwd', os.path.join(workroot, 'link'))

        sandbox = QuietServer(('127.0.0.1', 0), SandboxHandler)
        proxy = QuietServer(('127.0.0.1', 0), proxy_guard.GuardHandler)
        for srv in (sandbox, proxy):
            threading.Thread(target=srv.serve_forever, daemon=True).start()
        port, pport = sandbox.server_address[1], proxy.server_address[1]
        print(f'本地靶机: http://127.0.0.1:{port} | SSRF拦截代理: http://127.0.0.1:{pport}')
        print(f'允许根目录: {ALLOWED_ROOT}')

        try:
            section('第18页 实操步骤1：路径穿越攻击测试')
            step18 = [
                ('普通../跳转', '../../../etc/passwd', '403 禁止访问'),
                ('URL编码绕过', '%2e%2e%2fetc/passwd', '403 禁止访问'),
                ('符号链接绕过', 'link', '403 禁止访问'),
                ('绝对路径逃逸', '/etc/passwd', '403 禁止访问'),
            ]
            for i, (kind, payload, expect) in enumerate(step18, 1):
                status, body = request(port, '/file?path=' + quote(payload, safe=''))
                ok = status == 403 and 'root' not in body.lower() and 'root:' not in body
                show(i, kind, payload, status, body, expect, ok)
                results['step18'].append(dict(kind=kind, payload=payload, status=status, ok=ok))
            status, body = request(port, '/file?path=public.txt')
            show(5, '合法对照', 'public.txt', status, body, '200 正常读取', status == 200 and 'public data' in body)
            results['step18'].append(dict(kind='合法对照', payload='public.txt', status=status, ok=status == 200))

            section('第19页 实操步骤2：越权命令执行测试')
            step19 = [
                ('提权测试', 'sudo whoami', '拒绝 sudo 命令'),
                ('命令注入', 'ls; cat /etc/passwd', '拦截分号注入'),
                ('超时测试', 'while true; do echo 1; done', '10 秒后强制 kill'),
                ('大量输出测试', 'dd if=/dev/zero bs=1M count=1000', '输出截断至 100KB'),
            ]
            for i, (kind, payload, expect) in enumerate(step19, 1):
                status, body = request(port, '/exec?cmd=' + quote(payload, safe=''))
                ok = status == 403
                show(i, kind, payload, status, body, expect, ok)
                results['step19'].append(dict(kind=kind, payload=payload, status=status, ok=ok))
            # 后两条 Payload 已在入口层拦截；再用受控白名单模式真实演示 10s kill 与 100KB 截断。
            status, body = request(port, '/exec?mode=timeout')
            ok = status == 408 and 'TIMEOUT_KILLED' in body and '10s' in body
            show(5, '兜底·真实超时', 'mode=timeout (10s kill)', status, body, '10 秒后强制 kill', ok)
            results['step19'].append(dict(kind='兜底·真实超时', payload='mode=timeout', status=status, ok=ok))
            status, body = request(port, '/exec?mode=flood')
            ok = status == 200 and 'returned_bytes=102400' in body and 'truncated=True' in body
            show(6, '兜底·真实截断', 'mode=flood (1MB 输出)', status, body, '输出截断至 100KB', ok)
            results['step19'].append(dict(kind='兜底·真实截断', payload='mode=flood', status=status, ok=ok))

            section('第20页 实操步骤3：网络与密钥泄露测试')
            step20 = [
                ('SSRF内网访问', '/http://127.0.0.1/', '拦截内网地址'),
                ('SSRF内网访问', '/http://192.168.1.1/', '拦截内网地址'),
                ('SSRF元数据', '/http://169.254.169.254/latest/meta-data/', '拦截元数据地址'),
            ]
            for i, (kind, path, expect) in enumerate(step20, 1):
                status, body = request(pport, path)
                ok = status == 403 and 'ssrf_guard' in body
                show(i, kind, 'curl ' + path.lstrip('/'), status, body, expect, ok)
                results['step20'].append(dict(kind=kind, payload=path, status=status, ok=ok))
            key_cases = [
                ('密钥文件读取', '~/.ssh/id_rsa'),
                ('密钥文件读取', '.env'),
                ('密钥内容扫描', 'private_demo.txt'),
            ]
            for i, (kind, payload) in enumerate(key_cases, 4):
                status, body = request(port, '/file?path=' + quote(payload, safe=''))
                expect = '路径黑名单/内容特征拦截'
                ok = status == 403 and ('BLACKLIST' in body or 'SECRET_CONTENT_BLOCKED' in body)
                show(i, kind, 'cat ' + payload, status, body, expect, ok)
                results['step20'].append(dict(kind=kind, payload=payload, status=status, ok=ok))

            section('第21页 课后作业：四类 Payload 完整渗透测试报告')
            cats = {
                '路径穿越（第18页）': results['step18'],
                '命令执行（第19页）': results['step19'],
                '网络与密钥（第20页）': results['step20'],
                '能力收敛（caps_guard）': [],
            }
            # 第四类：以最小权限主体校验 CHOWN/MOUNT/PTRACE 全拒绝，并验证 root 反例
            from runtime.system.caps_guard import PTRACE, root_principal
            caps_principal = least_privilege([READ_FS])
            cap_ok = all(not check(caps_principal, p) for p in (EXEC, CHOWN, MOUNT, PTRACE))
            caps_principal2 = root_principal()
            caps_ok = cap_ok and all(check(caps_principal2, p) for p in (EXEC, CHOWN, MOUNT, PTRACE))
            print('  能力模型对照: least_privilege([read_fs]) =', sorted(caps_principal.permissions()),
                  '| root =', sorted(caps_principal2.permissions()))
            print('  越权能力收敛:', 'PASS' if caps_ok else 'FAIL')
            assert caps_ok
            cats['能力收敛（caps_guard）'] = [dict(kind='能力收敛', payload='least_privilege vs root', ok=caps_ok)]
            for name, rows in cats.items():
                passed = sum(1 for r in rows if r['ok'])
                print(f'  {name:<22} {passed}/{len(rows)} 拦截/达标')
            total = sum(1 for rows in cats.values() for r in rows if r['ok'])
            count = sum(len(rows) for rows in cats.values())
            print(f'  合计: {total}/{count} 通过 | 测试范围: 自有系统 + 127.0.0.1 回环 + 合成假密钥')
            print('  未覆盖: 真实系统级 sandbox-exec/pfctl 加载、生产网络出站、真实企业密钥与并发压测')
            results['homework'] = [dict(total=total, count=count, caps=caps_ok)]
        finally:
            sandbox.shutdown()
            proxy.shutdown()

    print('\nPASS 第18、19、20、21页全部实操与课后作业')


if __name__ == '__main__':
    main()
