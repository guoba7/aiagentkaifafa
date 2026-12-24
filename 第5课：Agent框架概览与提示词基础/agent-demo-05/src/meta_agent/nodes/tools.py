"""示例工具 + 默认工具集（配合 ToolNode 使用）。"""
from __future__ import annotations

import ast
import operator as op
from datetime import datetime

from langchain_core.tools import tool

_BIN_OPS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.Pow: op.pow,
}


def _safe_eval(node: ast.AST):
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) is ast.USub:
        return -_safe_eval(node.operand)
    raise ValueError("不支持的表达式")


@tool
def calculator(expression: str) -> str:
    """计算数学表达式，如 '2 + 3 * 4'。仅支持 + - * / ** 和括号。"""
    return str(_safe_eval(ast.parse(expression, mode="eval")))


@tool
def get_current_time() -> str:
    """获取当前日期和时间。"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


DEFAULT_TOOLS = [calculator, get_current_time]
