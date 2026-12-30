# 04 · 身份与访问控制

> 对应实现：`runtime/identity/`（`auth_guard.py`、`acl_guard.py`、`session_guard.py`）
> 对应实验：`labs/identity/`（越权 IDOR、认证绕过）

## 1. 威胁模型

这一层回答两个问题：**你是谁（认证）**、**你能做什么（授权）**。常见漏洞：

- **认证绕过**：弱口令、硬编码密钥、未校验的「记住我」、逻辑缺陷（直接访问受保护接口）。
- **越权（IDOR, Insecure Direct Object Reference）**：通过可预测的 ID 访问他人资源
  （`/user/1` 改成 `/user/2`），分**水平越权**（同角色跨用户）与**垂直越权**（低权限做高权限事）。
- **会话缺陷**：可预测的会话 ID、无超时、cookie 未加 `HttpOnly/Secure/SameSite`。

## 2. 防御原理

### 2.1 认证（auth_guard）
- 密码存储：**绝不存明文**，用 `PBKDF2` 加盐慢哈希（`hashlib.pbkdf2_hmac`）。
- 密码比对：**恒时比较**（`hmac.compare_digest`），防时序侧信道。
- 令牌：用 `secrets.token_urlsafe` 生成高熵随机会话令牌。

### 2.2 授权 / 越权（acl_guard）
- **对象级归属校验**：每次访问资源都校验 `resource.owner == current_user`，不能只靠 URL 里的 ID。
- **基于角色的访问控制（RBAC）**：`role → permissions` 映射，缺失即拒绝。

### 2.3 会话（session_guard）
- 强制 `HttpOnly`、`Secure`、`SameSite` 属性。
- 会话超时 + 登录后轮换令牌（防会话固定）。

## 3. 实现流程讲解

`acl_guard.py` 的鉴权流水线：

```
authorize(current_user, resource, action)
  ├─ 取 current_user.role → 权限集合
  ├─ 校验 action 是否在权限集合（RBAC）
  └─ 校验 resource.owner_id == current_user.id（对象级，防 IDOR）
     任一不满足 → deny
```

`auth_guard.py` 的密码校验流水线：

```
verify_password(plain, stored_hash)
  ├─ 从 stored_hash 拆出 salt + iterations + digest
  ├─ 用同样参数重算 pbkdf2(plain, salt)
  └─ hmac.compare_digest(重算结果, 存储 digest)  # 恒时比较
```

## 4. 上手

```bash
python3 -m unittest tests.test_guards -v
```

详细攻击与拦截见 `labs/identity/` 两个实验室。
