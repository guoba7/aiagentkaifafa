"""第9课：Python 3.11，纯标准库、模拟数据、无模型调用、无外部写操作。"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace
import hashlib
import json
import time


ROWS = [
    {"order_id": "S-101", "tenant_id": "t-a", "date": "2026-09-05", "status": "paid", "qty": 2, "unit_cents": 19900},
    {"order_id": "S-102", "tenant_id": "t-a", "date": "2026-09-08", "status": "paid", "qty": 1, "unit_cents": 9900},
    {"order_id": "S-103", "tenant_id": "t-a", "date": "2026-09-20", "status": "paid", "qty": 3, "unit_cents": 5000},
    {"order_id": "S-104", "tenant_id": "t-a", "date": "2026-09-22", "status": "cancelled", "qty": 1, "unit_cents": 99900},
    {"order_id": "S-105", "tenant_id": "t-a", "date": "2026-08-15", "status": "paid", "qty": 1, "unit_cents": 99900},
    {"order_id": "S-201", "tenant_id": "t-b", "date": "2026-09-10", "status": "paid", "qty": 1, "unit_cents": 99900},
]


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Auth:
    # 生产环境必须由已验证的后端登录态构建；实例类型本身不是认证证明。
    tenant_id: str = "t-a"
    permissions: frozenset = frozenset({"sales:read"})


@dataclass(frozen=True)
class Goal:
    period: str = "2026-09"
    status: str = "paid"
    scope: str = "current_tenant"
    delivery: str = "local_summary_only"


@dataclass(frozen=True)
class Step:
    id: str
    tool: str
    deps: tuple[str, ...]
    args: dict
    success: str


# 每个工具允许的成功标准由程序登记，候选计划不能改成“返回任何内容都算成功”。
SPECS = {
    "read_table": ({"period"}, "table_ready"),
    "check_quality": ({"table"}, "quality_ok"),
    "analyze_sales": ({"table"}, "stats_valid"),
    "generate_summary": ({"stats"}, "summary_grounded"),
    "render_summary": ({"stats"}, "summary_grounded"),
}


def make_plan():
    return [
        Step("read", "read_table", (), {"period": "2026-09"}, "table_ready"),
        Step("quality", "check_quality", ("read",), {"table": {"$ref": "read"}}, "quality_ok"),
        Step("analyze", "analyze_sales", ("quality",), {"table": {"$ref": "quality"}}, "stats_valid"),
        Step("summary", "generate_summary", ("analyze",), {"stats": {"$ref": "analyze"}}, "summary_grounded"),
    ]


def references(value):
    if isinstance(value, dict):
        if "$ref" in value:
            if set(value) != {"$ref"} or not isinstance(value["$ref"], str):
                raise ValueError("INVALID_REFERENCE")
            return {value["$ref"]}
        return set().union(*(references(v) for v in value.values())) if value else set()
    if isinstance(value, (list, tuple)):
        return set().union(*(references(v) for v in value)) if value else set()
    return set()


def validate_plan(plan, goal=Goal()):
    if not isinstance(plan, list) or not 1 <= len(plan) <= 6:
        raise ValueError("PLAN_SIZE")
    if not all(isinstance(s, Step) for s in plan):
        raise ValueError("STEP_TYPE")
    ids = [s.id for s in plan]
    if any(not isinstance(i, str) or not i for i in ids) or len(ids) != len(set(ids)):
        raise ValueError("DUPLICATE_OR_EMPTY_ID")
    by_id = {s.id: s for s in plan}
    allowed_parent = {"check_quality": {"read_table"}, "analyze_sales": {"check_quality"},
                      "generate_summary": {"analyze_sales"}, "render_summary": {"analyze_sales"}}
    for s in plan:
        if s.tool not in SPECS:
            raise ValueError("TOOL_NOT_ALLOWED")
        keys, criterion = SPECS[s.tool]
        if not isinstance(s.args, dict) or set(s.args) != keys or s.success != criterion:
            raise ValueError("INVALID_STEP_CONTRACT")
        if not isinstance(s.deps, tuple) or len(set(s.deps)) != len(s.deps) or not set(s.deps) <= set(ids):
            raise ValueError("MISSING_DEPENDENCY")
        if references(s.args) != set(s.deps):
            raise ValueError("REFERENCE_DEPENDENCY_MISMATCH")
        if s.tool != "read_table":
            # 教学中只允许单一、完整的验证结果引用，不接受模型编造统计字典。
            if len(s.deps) != 1 or list(s.args.values()) != [{"$ref": s.deps[0]}]:
                raise ValueError("VERIFIED_REFERENCE_REQUIRED")
            if by_id[s.deps[0]].tool not in allowed_parent[s.tool]:
                raise ValueError("UPSTREAM_CONTRACT_MISMATCH")
        if s.tool == "read_table" and s.args["period"] != goal.period:
            raise ValueError("GOAL_CHANGED")
    if goal.status != "paid" or goal.scope != "current_tenant" or goal.delivery != "local_summary_only":
        raise ValueError("GOAL_NOT_SUPPORTED")
    # Kahn 风格的拓扑检查：列表顺序不是依赖是否成立的依据。
    done = set()
    while len(done) < len(plan):
        ready = [s.id for s in plan if s.id not in done and set(s.deps) <= done]
        if not ready:
            raise ValueError("DEPENDENCY_CYCLE")
        done.update(ready)
    if plan[-1].tool not in {"generate_summary", "render_summary"}:
        raise ValueError("NO_FINAL_SUMMARY")
    return True


def descendants(plan, root):
    affected = {root}
    while True:
        expanded = affected | {s.id for s in plan if set(s.deps) & affected}
        if expanded == affected:
            return affected
        affected = expanded


def totals(table):
    rows = table["rows"]
    return {"period": table["period"], "status": "paid", "snapshot": table["snapshot"],
            "order_count": len(rows), "units": sum(r["qty"] for r in rows),
            "total_cents": sum(r["qty"] * r["unit_cents"] for r in rows),
            "source_ids": [r["order_id"] for r in rows]}


def table_valid(table, goal, auth):
    if not isinstance(table, dict) or set(table) != {"rows", "period", "snapshot"}:
        return False
    rows = table["rows"]
    if not isinstance(rows, list) or table["period"] != goal.period or not isinstance(table["snapshot"], str):
        return False
    required = {"order_id", "tenant_id", "date", "status", "qty", "unit_cents"}
    for r in rows:
        if not isinstance(r, dict) or set(r) != required:
            return False
        if not all(isinstance(r[k], str) for k in ("order_id", "tenant_id", "date", "status")):
            return False
        if r["tenant_id"] != auth.tenant_id or not r["date"].startswith(goal.period + "-") or r["status"] != goal.status:
            return False
        if type(r["qty"]) is not int or type(r["unit_cents"]) is not int or r["qty"] < 1 or r["unit_cents"] < 0:
            return False
    return len({r["order_id"] for r in rows}) == len(rows)


class ToolFailure(Exception):
    def __init__(self, code, replannable=False):
        super().__init__(code)
        self.code, self.replannable = code, replannable


@dataclass
class Record:
    state: str
    output: dict | None = None
    error: str | None = None
    revision: int = 1
    input_hash: str = ""


class Engine:
    """同步教学执行器：本地快速函数；不声称能中断阻塞的网络调用。"""
    def __init__(self, plan=None, goal=Goal(), auth=Auth(), *, max_calls=8, max_replans=1,
                 wall_seconds=30, faults=None, clock=time.monotonic):
        self.goal, self.auth = goal, auth
        self.plan = deepcopy(make_plan() if plan is None else plan)
        validate_plan(self.plan, goal)
        if type(max_calls) is not int or max_calls < 1 or type(max_replans) is not int or max_replans < 0 or wall_seconds <= 0:
            raise ValueError("INVALID_BUDGET")
        self.max_calls, self.max_replans = max_calls, max_replans
        self.clock, self.deadline = clock, clock() + wall_seconds
        self.calls = self.replans = 0
        self.revision = 1
        self.records, self.trace, self.history, self.seen = {}, [], [], set()
        self.faults = faults or {}
        self.status, self.failed_id = "READY", None

    def resolve(self, value):
        if isinstance(value, dict):
            if set(value) == {"$ref"}:
                rec = self.records[value["$ref"]]
                if rec.state != "SUCCEEDED":
                    raise ValueError("DEPENDENCY_NOT_VERIFIED")
                return deepcopy(rec.output)
            return {k: self.resolve(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.resolve(v) for v in value]
        return value

    def invoke(self, step, args):
        if "sales:read" not in self.auth.permissions:
            raise ToolFailure("PERMISSION_DENIED")
        if self.faults.get(step.tool) == "timeout":
            # 故障注入：立即抛模拟错误，不实际等待网络。
            raise ToolFailure("SIMULATED_TIMEOUT", True)
        if step.tool == "read_table":
            rows = [deepcopy(r) for r in ROWS if r["tenant_id"] == self.auth.tenant_id
                    and r["date"].startswith(self.goal.period + "-") and r["status"] == self.goal.status]
            return {"rows": rows, "period": self.goal.period, "snapshot": "sales-demo-v1"}
        if step.tool == "check_quality":
            if not table_valid(args["table"], self.goal, self.auth):
                raise ToolFailure("TABLE_QUALITY_FAILED")
            return deepcopy(args["table"])
        if step.tool == "analyze_sales":
            return totals(args["table"])
        # 两个摘要工具使用同样的事实契约；备用模板不改变范围与口径。
        facts = deepcopy(args["stats"])
        if self.faults.get(step.tool) == "wrong_total":
            facts["total_cents"] += 100
        return {"facts": facts, "note": "仅汇总已支付销售，不推断增长原因。",
                "method": "template" if step.tool == "render_summary" else "scripted_candidate"}

    def accept(self, step, args, output):
        if step.tool in {"read_table", "check_quality"}:
            return table_valid(output, self.goal, self.auth)
        if step.tool == "analyze_sales":
            return isinstance(output, dict) and output == totals(args["table"])
        # 这里只验证结构化关键事实，不能泛化为能证明任意自然语言叙述都真实。
        return (isinstance(output, dict) and output.get("facts") == args["stats"]
                and isinstance(output.get("note"), str))

    def snapshot(self):
        return {"status": self.status, "calls": self.calls, "replans": self.replans,
                "revision": self.revision, "states": {k: v.state for k, v in self.records.items()},
                "failed_id": self.failed_id}

    def run(self):
        if self.status in {"SUCCEEDED", "STOPPED", "BUDGET_EXHAUSTED", "REPEAT_BLOCKED", "NEEDS_REPLAN"}:
            return self.snapshot()
        while True:
            # 成功后不启动新动作；每次外部动作之前才检查剩余调用/时间。
            if len(self.records) == len(self.plan) and all(r.state == "SUCCEEDED" for r in self.records.values()):
                self.status = "SUCCEEDED"
                return self.snapshot()
            if self.calls >= self.max_calls or self.clock() >= self.deadline:
                self.status = "BUDGET_EXHAUSTED"
                return self.snapshot()
            ready = [s for s in self.plan if s.id not in self.records
                     and all(self.records.get(d) is not None and self.records[d].state == "SUCCEEDED" for d in s.deps)]
            if not ready:
                self.status = "STOPPED"
                return self.snapshot()
            step = ready[0]
            args = self.resolve(step.args)
            signature = fingerprint({"tool": step.tool, "args": args})
            if signature in self.seen:
                self.status, self.failed_id = "REPEAT_BLOCKED", step.id
                self.trace.append({"event": "REPEAT_BLOCKED", "step": step.id, "signature": signature})
                return self.snapshot()
            self.seen.add(signature)
            self.calls += 1
            self.records[step.id] = Record("RUNNING", revision=self.revision, input_hash=signature)
            self.trace.append({"event": "START", "step": step.id, "tool": step.tool, "call": self.calls})
            try:
                output = self.invoke(step, args)
                if self.clock() >= self.deadline:
                    self.records[step.id] = Record("FAILED", error="DEADLINE_AFTER_CALL", revision=self.revision)
                    self.status, self.failed_id = "BUDGET_EXHAUSTED", step.id
                    return self.snapshot()
                if not self.accept(step, args, output):
                    raise ToolFailure("SUCCESS_CRITERION_FAILED", True)
            except ToolFailure as exc:
                self.records[step.id] = Record("FAILED", error=exc.code, revision=self.revision, input_hash=signature)
                self.status = "NEEDS_REPLAN" if exc.replannable else "STOPPED"
                self.failed_id = step.id
                self.trace.append({"event": "FAILED", "step": step.id, "code": exc.code})
                return self.snapshot()
            self.records[step.id] = Record("SUCCEEDED", deepcopy(output), revision=self.revision, input_hash=signature)
            self.trace.append({"event": "ACCEPTED", "step": step.id, "output_hash": fingerprint(output)})

    def replan(self, replacements):
        """只接受受影响节点的替换；不是修改目标、授权或总预算的入口。"""
        if self.status != "NEEDS_REPLAN":
            raise ValueError("REPLAN_NOT_ALLOWED")
        if self.replans >= self.max_replans or self.calls >= self.max_calls or self.clock() >= self.deadline:
            self.status = "BUDGET_EXHAUSTED"
            return self.snapshot()
        self.replans += 1  # 候选被拒绝也消耗提议额度，避免无限生成候选。
        affected = descendants(self.plan, self.failed_id)
        if not isinstance(replacements, dict) or not set(replacements) <= affected or self.failed_id not in replacements:
            raise ValueError("PATCH_OUTSIDE_AFFECTED")
        if any(not isinstance(v, Step) or v.id != k for k, v in replacements.items()):
            raise ValueError("PATCH_ID_CHANGED")
        candidate = [deepcopy(replacements.get(s.id, s)) for s in self.plan]
        validate_plan(candidate, self.goal)
        # 新方案也不能把一个未失效结果改为依赖已失效节点。
        for s in candidate:
            if s.id not in affected and set(s.deps) & affected:
                raise ValueError("PRESERVED_DEPENDENCY_CHANGED")
        self.history.append({"revision": self.revision, "affected": sorted(affected),
                             "records": deepcopy(self.records)})
        for sid in affected:
            self.records.pop(sid, None)
        self.plan = candidate
        self.revision += 1
        self.trace.append({"event": "REPLAN_COMMITTED", "affected": sorted(affected), "revision": self.revision})
        self.status, self.failed_id = "READY", None
        return self.snapshot()


def fallback_summary(engine):
    step = next(s for s in engine.plan if s.id == "summary")
    return engine.replan({"summary": replace(step, tool="render_summary")})


def verify_examples():
    good = Engine()
    assert good.run()["status"] == "SUCCEEDED"
    assert good.records["analyze"].output["total_cents"] == 64700
    faulty = Engine(faults={"generate_summary": "wrong_total"})
    assert faulty.run()["status"] == "NEEDS_REPLAN"
    before = faulty.records["read"].input_hash
    fallback_summary(faulty)
    assert faulty.run()["status"] == "SUCCEEDED"
    assert faulty.calls == 5 and faulty.replans == 1
    assert faulty.records["read"].input_hash == before
    return good.snapshot(), faulty.snapshot()


if __name__ == "__main__":
    print(json.dumps(verify_examples(), ensure_ascii=False, indent=2))
