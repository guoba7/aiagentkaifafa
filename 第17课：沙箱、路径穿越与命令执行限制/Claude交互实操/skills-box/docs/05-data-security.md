# 05 · 数据安全

数据层保护信息的机密性、完整性与可用性，即使其他层被突破，也应让敏感数据难以被直接读取或滥用。本域实验室位于 `labs/data/`，防护原语位于 `runtime/data/`，全部使用合成假数据。

## 1. 威胁模型

- **敏感文件泄漏**：接口直接读取并返回 `.env`、`id_rsa`、`id_ed25519`、`*.pem`、`*.key`、`.aws/credentials` 等敏感文件。
- **硬编码与私钥泄漏**：源码、配置或响应中出现 PEM/OpenSSH 私钥块、AWS Access Key（`AKIA` 前缀）或高熵 API 令牌。
- **日志泄漏**：登录日志、调试输出明文记录口令、令牌、Cookie 或 `Authorization` 头。
- **弱口令存储**：明文保存口令、使用无盐快速哈希，或使用普通 `==` 比较带来计时侧信道。
- **脱敏不彻底**：只替换部分字段，响应或落盘日志中仍残留私钥正文、令牌或结构化机密。

保护对象包括：密钥与私钥文件、云凭据、访问令牌、会话口令及包含敏感字段的日志。

## 2. 防御原理

### 2.1 口令哈希与常量时间比较：`runtime/data/crypto_helper.py`

`hash_password` 使用 `hashlib.pbkdf2_hmac`（HMAC-SHA256）配合 `secrets.token_bytes` 随机盐与默认 200000 次迭代，输出自描述字符串 `pbkdf2_sha256$迭代次数$盐hex$哈希hex`；`verify_password` 按存储格式重新派生并调用 `constant_time_compare`，底层使用 `hmac.compare_digest` 避免普通 `==` 提前返回造成的计时差异。该模块是教学示例而非生产 KMS；生产应使用 Argon2id/scrypt/bcrypt、KMS/HSM 与泄露口令黑名单。

### 2.2 脱敏：`runtime/data/masker.py`

`mask_secret(text)` 组合两类规则：先复用 `secret_guard.find_secret_spans` 把私钥块、AWS Access Key、高熵令牌整段替换为 `[REDACTED]`；再按键值规则替换 `password=`、`token=`、`api_key`、`Authorization: Bearer ...` 以及 JSON 引号字段的值，保留字段名，例如 `password=[REDACTED]`。脱敏是不可逆字符串替换，不能替代加密或访问控制。

### 2.3 敏感文件与内容识别：`runtime/data/secret_guard.py`

`is_secret_filename(name)` 按文件名/路径黑名单识别 `.env`、`.env.*`、`id_rsa`、`id_ed25519`、`*.pem`、`*.key`、`.aws/credentials`、`credentials` 等；`shannon_entropy(s)` 计算香农熵；`scan_secret_content(text)` 返回命中的规则标签：`private_key`（PEM/OpenSSH 私钥块）、`aws_access_key`（`AKIA` 等前缀）、`high_entropy`（长度不少于 20 且熵不低于 3.5 bit/字符）。高熵规则是启发式，可能对长哈希/标识符产生误报或漏报，应按“宁可多脱敏”使用。

## 3. 实现流程讲解

1. **文件读取前**：先校验 `is_secret_filename(filename)`，命中黑名单直接拒绝返回原始内容（必要时先脱敏再输出占位提示）。
2. **内容输出前**：调用 `scan_secret_content(content)` 获取规则标签；只要命中或文件名敏感，就用 `mask_secret(content)` 生成只含 `[REDACTED]` 的响应。
3. **日志落盘前**：拼装日志后先调用 `mask_secret(log_line)`，确认不含明文口令/令牌，再写入本地临时日志文件；日志目录同样应使用 `fs_guard` 限制。
4. **口令存储与校验**：只保存 `hash_password` 结果；登录时用 `verify_password` 做常量时间校验，不保存、不打印明文口令。
5. **实验对照**：`labs/data/sensitive_leak.py` 演示直接返回合成假私钥/假 AKIA 凭据，加固侧同时使用文件名黑名单与内容扫描；`labs/data/log_masking.py` 演示明文落盘与 `mask_secret` 脱敏后落盘的差异。

## 4. 上手

```bash
# 文件名黑名单与内容扫描（合成假 AKIA 样例）
python3 -c "from runtime.data import secret_guard; print(secret_guard.is_secret_filename('.aws/credentials'), secret_guard.scan_secret_content('aws=AKIAFAKE000000000000'))"

# 脱敏：私钥块/高熵令牌/敏感字段替换为 [REDACTED]
python3 -c "from runtime.data import masker; print(masker.mask_secret('password=FakePassw0rd!2024 token=tok_fake_5f3a9c2e7b1d4a6f8c0e'))"

# 口令哈希与常量时间校验（合成口令，仅演示）
python3 -c "from runtime.data import crypto_helper; h=crypto_helper.hash_password('demo-pass', iterations=1000); print(crypto_helper.verify_password('demo-pass', h), crypto_helper.verify_password('wrong', h))"

# 相关单元测试
python3 -m unittest tests.test_network_data_guards.CryptoHelperTests tests.test_guards.SecretGuardTests tests.test_guards.MaskerTests -v
```
