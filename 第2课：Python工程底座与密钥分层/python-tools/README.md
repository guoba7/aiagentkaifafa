# python-tools

FastAPI 后端项目基座，包含多环境配置、结构化日志收集、统一业务报错封装、独立测试模块、风险控制、第三方大模型接入与密钥隔离、CI 脚本。

## 目录结构

```
app/
├── main.py                 # 应用工厂 + lifespan
├── core/                   # 配置 / 日志 / 异常 / 响应 / 密钥 / 上下文
├── middleware/             # request_id、access_log 中间件
├── api/v1/                 # 路由层
├── risk/                   # 风险控制（限频 / 敏感数据检测 / 策略）
├── services/llm/           # 第三方大模型接入（provider / factory / guard）
├── schemas/                # Pydantic 模型
└── models/                 # 数据模型（预留）
config/                     # 环境配置（.env.{env}）与密钥模板
tests/                      # 测试模块（unit / integration）
```

## 环境配置

通过 `APP_ENV`（`test` / `dev` / `staging` / `prod`）选择 `config/.env.{env}`：

```bash
APP_ENV=dev uvicorn app.main:app --reload
# 或
make run APP_ENV=staging
```

各环境差异由 `app/core/config.py` 的 `Settings` 定义，字段不同值在各 `.env.{env}` 中覆盖。

## 密钥隔离

密钥与普通配置完全分离：

- `config/.env.{env}` —— 非敏感配置，**已提交**作为模板。
- `config/.env.secrets` —— 真实密钥，**被 gitignore，绝不提交**。可复制 `config/.env.secrets.example` 填写。
- 读取优先级（`app/core/secrets.py` 的 `get_secret`）：**进程环境变量 > `.env.secrets` 文件 > 默认值**。
- 生产环境请通过 CI / K8s Secret 注入环境变量，不要落地到文件。

## 日志

基于 loguru，输出结构化 JSON 到 stdout（容器/ELK/Loki 直接采集），可选文件滚动：

```json
{"time":"...","level":"INFO","message":"request completed","request_id":"...","method":"GET","path":"/api/v1/health","status":200,"elapsed_ms":12.3}
```

每条请求由中间件注入 `request_id`，贯穿整条链路日志；调用大模型时**不落明文 prompt/密钥**，只记审计信息。

## 业务报错

`app/core/exceptions.py` 统一封装：

| 错误码 | 含义 |
|---|---|
| `0` | 成功 |
| `10001` | 参数校验失败 |
| `10002` | 资源不存在 |
| `10003` | 权限不足 |
| `10004` | 风险控制拦截 |
| `20001` | 大模型调用失败 |
| `50000` | 服务器内部错误 |

路由内直接 `raise AppError(...)`，全局 handler 统一转成 `{"code", "message", "data"}`；未捕获异常只记日志、不外泄。

## 风险控制

`app/risk/` 提供可组合检查链：滑窗限频 + 敏感数据（密钥/PII）检测，`RiskPolicy.evaluate()` 返回 `RiskResult`。`app/services/llm/guard.py` 在调用大模型前后执行风控与审计。

## 第三方大模型接入

`app/services/llm/` 抽象了 `LLMProvider`，内置 OpenAI 兼容实现（`httpx`），改 `LLM_API_BASE` 即可接任意 OpenAI 兼容的第三方模型。示例端点 `POST /api/v1/chat`：

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"message": "你好", "key": "user-1"}'
```

## 测试

```bash
make install-dev
make test          # APP_ENV=test pytest（含覆盖率）
```

测试模块独立于 `app/`，`conftest.py` 强制 `APP_ENV=test` 并提供 `TestClient`。

## CI

- **GitHub Actions**（`.github/workflows/ci.yml`）：`lint` → `test` → `build`
- **GitLab CI**（`.gitlab-ci.yml`）：`lint` → `test` → `build`（含覆盖率 artifact）

## 本地运行

> 目标 Python 版本为 **3.12+**，请用 3.12 重建虚拟环境（当前 `.venv` 为 3.9）。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
make run APP_ENV=dev
```
