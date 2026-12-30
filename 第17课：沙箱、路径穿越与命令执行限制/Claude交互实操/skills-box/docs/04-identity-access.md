# 04 · 身份与访问控制

身份与访问控制层回答两个问题：“你是谁”和“你能访问什么”。本域实验室位于 `labs/identity/`，防护原语位于 `runtime/identity/`，核心原则是服务端校验、默认拒绝、最小权限与租户隔离。

## 1. 威胁模型

- **前端鉴权绕过**：管理按钮只在界面上隐藏，服务端端点不校验会话，攻击者伪造 `ui_admin_button_visible`、`ui_role` 或直接调用接口即可执行管理动作。
- **越权访问（IDOR）**：接口只按记录 id 查表返回，不校验当前主体是否为记录所有者或同租户成员，修改 id 即可跨用户、跨租户读取。
- **会话令牌伪造与重放**：使用空令牌、非法格式、伪造令牌或已吊销令牌访问接口。
- **会话永不过期**：令牌签发后长期有效，过期会话仍可继续调用。
- **权限粒度过粗**：普通用户拥有管理员权限，或缺失字段时被误判为允许。

保护对象包括：管理端点、用户记录与资源、服务端会话状态与权限白名单。

## 2. 防御原理

### 2.1 认证与权限校验：`runtime/identity/auth_guard.py`

`issue_session` 生成带 `sess_` 随机令牌、主体、租户、权限白名单与签发/过期时间戳的会话；`is_valid_token` 校验令牌格式与吊销状态；`revoke_token` 把令牌加入进程内吊销集合；`validate_token(token, session=None, now=None)` 联合校验令牌与会话时间窗口；`require_auth(session, permission, now=None)` 在服务端默认拒绝：会话结构、令牌、吊销、有效期、主体、显式未认证标记与权限白名单全部通过才返回 `True`，完全忽略客户端 UI 标记。

### 2.2 所有者与租户隔离：`runtime/identity/acl_guard.py`

`can_access(subject, resource, owner)` 默认拒绝：主体与所有者结构合法、资源归属字段（如 `owner_id`、`tenant`）与 `owner` 一致，并且满足“本人访问”或“同非空租户访问”之一才放行。跨租户、无共享租户的不同用户、空租户、空字段、资源归属与 owner 不一致均拒绝；不提供隐式管理员通配。

### 2.3 会话有效期：`runtime/identity/session_guard.py`

`create_session_window` 生成 `(issued_at, expires_at)`；`is_expired`、`session_expired`、`is_session_valid`、`remaining_ttl` 基于 Unix 时间戳判断，有效条件为 `issued_at <= now < expires_at` 且窗口非空。缺失字段、NaN、bool、字符串时间戳或非法窗口一律按无效/过期处理；`now` 可显式传入，便于确定性测试。

## 3. 实现流程讲解

1. **登录签发**：调用 `auth_guard.issue_session(subject, tenant, permissions, ttl_seconds, now)`，得到随机令牌与会话时间窗口；生产环境应替换为持久化会话或签名令牌。
2. **每请求鉴权**：服务端端点先调用 `require_auth(session, permission, now)`，拒绝未认证、伪造/吊销令牌、过期令牌和无权限请求。
3. **细粒度授权**：取到资源后，用 `acl_guard.can_access(subject, resource, owner)` 校验所有者/租户边界，越权返回拒绝，不返回记录。
4. **审计与监控**：登录成功、鉴权失败、越权拒绝等事件应交给 `runtime/monitoring/audit_logger.py` 记录（见 06 篇）。
5. **实验对照**：`labs/identity/auth_bypass.py` 对比“前端隐藏按钮 + 伪造 UI 标记”与 `require_auth`；`labs/identity/idor.py` 对比“按 id 直接读取”与 `can_access` 拦截跨租户记录。

## 4. 上手

```bash
# 服务端鉴权：有 profile:read 放行，请求 admin:manage 拒绝
python3 -c "import time; from runtime.identity import auth_guard; s=auth_guard.issue_session('alice','tenant-a',['profile:read'], now=time.time()); print(auth_guard.require_auth(s,'profile:read'), auth_guard.require_auth(s,'admin:manage'))"

# 租户/所有者隔离：本人放行，跨租户拒绝
python3 -c "from runtime.identity import acl_guard; alice={'id':'alice','tenant':'tenant-a'}; carol={'id':'carol','tenant':'tenant-b'}; print(acl_guard.can_access(alice,'doc-1',alice), acl_guard.can_access(alice,'doc-3',carol))"

# 会话有效期：到期时刻即失效
python3 -c "from runtime.identity import session_guard; s={'issued_at':100.0,'expires_at':160.0}; print(session_guard.is_session_valid(s, now=159.9), session_guard.is_session_valid(s, now=160.0))"

# 相关单元测试
python3 -m unittest tests.test_identity_monitoring_supply.SessionGuardTests tests.test_identity_monitoring_supply.AuthGuardTests tests.test_identity_monitoring_supply.AclGuardTests tests.test_guards.AclGuardTests -v
```
