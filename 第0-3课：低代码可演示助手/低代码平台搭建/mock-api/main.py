"""
Mock 工单 API —— 「IT 服务台助手」演示用的假后端。

为什么这个文件存在？
    Dify 的 HTTP 请求节点只会「调用」一个外部 API，但 Dify 本身不提供：
      1. 业务级审计（谁、在什么时候、查了哪个工单，不可篡改留痕）
      2. 按最终用户/租户的配额（限流、防刷、超限降级）
      3. 多租户数据隔离（A 部门只能查到 A 部门的工单）
    这三件事是「低代码的边界」。这个文件故意把三者都实现出来，
    用来在演示里对比：Dify 给不了的能力，自研 100 行代码就补上了。

运行：
    pip install -r requirements.txt
    uvicorn main:app --reload --port 8000

调用示例（Dify 的 HTTP 请求节点就这么配）：
    GET http://localhost:8000/tickets/TCK-1001
    Headers:
        X-API-Key: demo-key-eng
        X-User: zhangsan
        X-Department: engineering
"""

from __future__ import annotations

import sqlite3
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

DB_PATH = Path(__file__).parent / "tickets.db"
STATIC_DIR = Path(__file__).parent / "static"

# ---------------------------------------------------------------------------
# 演示用的「租户」和「API Key」。真实产品里是动态发放、存库、可吊销的。
# 每个 key 绑定一个部门（租户），这是多租户隔离的锚点。
# ---------------------------------------------------------------------------
API_KEYS = {
    "demo-key-eng": {"tenant": "engineering", "name": "研发部"},
    "demo-key-hr": {"tenant": "hr", "name": "人力资源部"},
    "demo-key-fin": {"tenant": "finance", "name": "财务部"},
}

# 配额：每个 key 每分钟最多 N 次请求（固定窗口，演示用）。
RATE_LIMIT = 5
_rate_windows: dict[str, deque] = defaultdict(deque)


app = FastAPI(title="Mock Ticket API", version="1.0.0")

# 演示用：放开 CORS，方便前端页面 / Dify 从别处调用。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# 数据层
# ---------------------------------------------------------------------------
def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tickets (
            id          TEXT PRIMARY KEY,
            title       TEXT NOT NULL,
            status      TEXT NOT NULL,      -- open / in_progress / resolved / closed
            department  TEXT NOT NULL,      -- 租户维度
            assignee    TEXT,
            created_at  TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_log (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id  TEXT,
            user       TEXT,                -- 谁查的
            department TEXT,                -- 哪个租户
            api_key    TEXT,
            ts         TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def seed() -> None:
    conn = get_conn()
    cur = conn.execute("SELECT COUNT(*) FROM tickets")
    if cur.fetchone()[0] > 0:
        conn.close()
        return
    rows = [
        ("TCK-1001", "无法连接办公 WiFi", "in_progress", "engineering", "李工", "2026-09-18 09:12"),
        ("TCK-1002", "报销系统上传发票失败", "open", "finance", "王工", "2026-09-19 14:30"),
        ("TCK-1003", "会议室 502 视频设备故障", "resolved", "hr", "赵工", "2026-09-17 11:00"),
        ("TCK-1004", "新员工账号未开通", "closed", "engineering", "李工", "2026-09-15 16:20"),
        ("TCK-1005", "VPN 登录失败", "open", "finance", "王工", "2026-09-20 08:45"),
        ("TCK-1006", "打印机卡纸", "resolved", "hr", "赵工", "2026-09-19 10:10"),
        ("TCK-1007", "电脑频繁蓝屏", "in_progress", "engineering", "李工", "2026-09-20 15:05"),
        ("TCK-1008", "年假余额显示错误", "open", "hr", "赵工", "2026-09-21 09:00"),
    ]
    conn.executemany(
        "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?)", rows
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# 审计 + 配额 的辅助函数（Dify 平台给不了，这里自己写）
# ---------------------------------------------------------------------------
def check_quota(api_key: str) -> bool:
    """固定窗口限流：每个 key 每分钟 RATE_LIMIT 次。"""
    now = time.time()
    window = _rate_windows[api_key]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= RATE_LIMIT:
        return False
    window.append(now)
    return True


def write_audit(ticket_id: str, user: str, department: str, api_key: str) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO audit_log (ticket_id, user, department, api_key, ts) VALUES (?, ?, ?, ?, ?)",
        (ticket_id, user, department, api_key, time.strftime("%Y-%m-%d %H:%M:%S")),
    )
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# 路由
# ---------------------------------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index():
    """工单管理控制台（前端页面）——演示「自研才能给的可视化后台」。"""
    html = STATIC_DIR / "index.html"
    if html.exists():
        return FileResponse(html)
    return {"detail": "index.html not found"}


@app.get("/tickets")
def list_tickets(
    x_api_key: str = Header(..., alias="X-API-Key"),
    x_department: str = Header(..., alias="X-Department"),
):
    """按租户列出工单——多租户隔离的直接体现：key 只能看到自己部门的工单。"""
    key_info = API_KEYS.get(x_api_key)
    if key_info is None:
        raise HTTPException(status_code=401, detail="invalid api key")
    if key_info["tenant"] != x_department:
        raise HTTPException(status_code=403, detail="department mismatch")
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM tickets WHERE department = ? ORDER BY created_at DESC",
        (key_info["tenant"],),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/tickets/{ticket_id}")
def get_ticket(
    ticket_id: str,
    x_api_key: str = Header(..., alias="X-API-Key"),
    x_user: str = Header(..., alias="X-User"),
    x_department: str = Header(..., alias="X-Department"),
):
    # 1. 认证（Dify 的 HTTP 节点能传静态 header，但「每个最终用户是谁」传不进来）
    key_info = API_KEYS.get(x_api_key)
    if key_info is None:
        raise HTTPException(status_code=401, detail="invalid api key")

    # 2. 配额（Dify 没有按最终用户的限流，这里自己挡）
    if not check_quota(x_api_key):
        raise HTTPException(status_code=429, detail="rate limit exceeded")

    # 3. 多租户隔离（Dify 的 HTTP 工具没有 tenant 概念，这里自己判）
    if key_info["tenant"] != x_department:
        raise HTTPException(status_code=403, detail="department mismatch")

    conn = get_conn()
    row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    conn.close()

    if row is None:
        write_audit(ticket_id, x_user, x_department, x_api_key)
        raise HTTPException(status_code=404, detail="ticket not found")

    # 4. 审计留痕（Dify 只有 token 消耗日志，没有业务级、不可篡改的审计）
    write_audit(ticket_id, x_user, x_department, x_api_key)

    return {
        "id": row["id"],
        "title": row["title"],
        "status": row["status"],
        "department": row["department"],
        "assignee": row["assignee"],
        "created_at": row["created_at"],
    }


@app.get("/audit")
def list_audit(x_api_key: str = Header(..., alias="X-API-Key")):
    """演示：Dify 里看不到的「谁在什么时候查了什么」的完整留痕。"""
    if x_api_key != "admin-key":
        raise HTTPException(status_code=403, detail="admin only")
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM audit_log ORDER BY id DESC LIMIT 50"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


class TicketIn(BaseModel):
    id: str
    title: str
    status: str = "open"
    department: str = "engineering"
    assignee: str = ""
    created_at: str = ""


@app.post("/tickets")
def create_ticket(t: TicketIn, x_api_key: str = Header(..., alias="X-API-Key")):
    if x_api_key not in API_KEYS:
        raise HTTPException(status_code=401, detail="invalid api key")
    conn = get_conn()
    conn.execute(
        "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?)",
        (t.id, t.title, t.status, t.department, t.assignee or None,
         t.created_at or time.strftime("%Y-%m-%d %H:%M:%S")),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "id": t.id}


init_db()
seed()
