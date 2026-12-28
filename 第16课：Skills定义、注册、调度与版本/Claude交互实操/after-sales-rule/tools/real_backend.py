"""真实后端：对接订单查询/退款 API（HTTP JSON），鉴权经环境变量注入。"""
import json
import os
import urllib.error
import urllib.request

from tools.backend import authorize
from tools.errors import OrderNotFoundError, RefundError


class RealBackend:
    def __init__(self, config, declared_tools=None):
        self.order_api = config.get("order_api", "")
        self.refund_api = config.get("refund_api", "")
        self.token_env = config.get("auth_token_env", "")
        self._declared_tools = declared_tools

    def _headers(self):
        token = os.environ.get(self.token_env, "") if self.token_env else ""
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _request(self, method, url, payload=None):
        # TODO: 按真实订单/退款 API 调整字段映射；此处为标准 JSON HTTP 调用骨架
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, headers=self._headers(), method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code == 404:
                raise OrderNotFoundError(f"订单不存在 (HTTP 404): {body}")
            raise RefundError(f"请求失败 HTTP {e.code}: {body}")

    def query_order(self, order_id):
        authorize("order_query", self._declared_tools)
        return self._request("GET", self.order_api.format(order_id=order_id))

    def refund(self, order_id, amount):
        authorize("refund_tool", self._declared_tools)
        return self._request("POST", self.refund_api, payload={"order_id": order_id, "amount": amount})
