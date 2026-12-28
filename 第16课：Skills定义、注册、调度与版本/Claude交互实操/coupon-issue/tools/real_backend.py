"""真实后端：对接用户查询/优惠券查询/发券 API（HTTP JSON），鉴权经环境变量注入。"""
import json
import os
import urllib.error
import urllib.request

from tools.backend import authorize
from tools.errors import CouponNotFoundError, IssueError, UserNotFoundError


class RealBackend:
    def __init__(self, config, declared_tools=None):
        self.user_api = config.get("user_api", "")
        self.coupon_api = config.get("coupon_api", "")
        self.issue_api = config.get("issue_api", "")
        self.token_env = config.get("auth_token_env", "")
        self._declared_tools = declared_tools

    def _headers(self):
        token = os.environ.get(self.token_env, "") if self.token_env else ""
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _request(self, method, url, payload=None, not_found_error=IssueError):
        # TODO: 按真实用户/优惠券/发券 API 调整字段映射；此处为标准 JSON HTTP 调用骨架
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, headers=self._headers(), method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code == 404:
                raise not_found_error(f"资源不存在 (HTTP 404): {body}")
            raise IssueError(f"请求失败 HTTP {e.code}: {body}")
        except urllib.error.URLError as e:
            raise IssueError(f"请求失败：{e.reason}")

    def query_user(self, user_id):
        authorize("user_query", self._declared_tools)
        url = self.user_api.format(user_id=user_id)
        return self._request("GET", url, not_found_error=UserNotFoundError)

    def query_coupon(self, coupon_id):
        authorize("coupon_query", self._declared_tools)
        url = self.coupon_api.format(coupon_id=coupon_id)
        return self._request("GET", url, not_found_error=CouponNotFoundError)

    def issue_coupon(self, user_id, coupon_id, discount_amount):
        authorize("coupon_issue_tool", self._declared_tools)
        return self._request(
            "POST",
            self.issue_api,
            payload={
                "user_id": user_id,
                "coupon_id": coupon_id,
                "discount_amount": discount_amount,
            },
        )
