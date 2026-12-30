# 07 · 供应链安全

供应链层保护“代码与依赖从哪里来、是否被篡改、构建产物是否可信”。本域实验室位于 `labs/supply_chain/`，防护原语位于 `runtime/supply_chain/`，全部离线运行，不调用 pip、不访问任何外部漏洞库或制品仓库。

## 1. 威胁模型

- **已知漏洞依赖**：`requirements.txt` 锁定或允许安装含公开漏洞的旧版本（如旧版 `requests`、`PyYAML`、`Jinja2`、`urllib3`）。
- **未锁定版本**：裸包名安装最新版本，构建不可复现，可能悄悄引入破坏性变更或被投毒版本。
- **依赖混淆与仿冒**：包名相似或来源不可信，安装到恶意包。
- **制品被替换**：构建产物或下载制品在传输、缓存、分发环节被篡改，摘要不一致。
- **摘要信任误区**：只校验摘要却把摘要与制品放在同一不可信通道，攻击者可同时替换两者；摘要校验不等于发布者签名验证。
- **构建环境不可追溯**：缺少依赖清单、SBOM 与来源记录。

保护对象包括：依赖清单、构建/发布制品、摘要与签名验证流程、构建环境本身。

## 2. 防御原理

### 2.1 离线依赖审计：`runtime/supply_chain/dep_audit.py`

`parse_requirements(text)` 解析 `requirements.txt` 风格文本：跳过注释、空行与 `-r`/`--index-url` 等选项行，支持 `package[extras]`、环境标记 `; python_version ...` 与版本约束（`==`、`>=`、`>`、`<=`、`<`、`~=`、`!=`），并按 PEP 503 风格规范化包名。`audit_requirements(text)` 对照内置离线教学规则表 `VULNERABLE_RULES`：`requests < 2.20.0`（CVE-2018-18074）、`pyyaml < 5.4`（CVE-2020-14343）、`jinja2 < 2.10.1`（CVE-2019-10906）、`urllib3 < 1.26.5`（CVE-2021-33503）。`specifier_allows_vulnerable` 判断约束是否允许低于修复版本的版本；只允许固定到修复版本才不告警。规则表仅用于课堂离线演示，不是完整或实时漏洞情报。

### 2.2 制品摘要校验：`runtime/supply_chain/signature_check.py`

`compute_digest`、`compute_file_digest` 使用 `hashlib` 计算 SHA-256/SHA-384/SHA-512 十六进制摘要；`verify_digest`、`verify_file_digest` 支持裸十六进制、`sha256:<hex>` 与 `sha256=<hex>` 形式，并用 `hmac.compare_digest` 做常量时间比较，拒绝 md5/sha1 与格式非法的期望值。该模块只是**基于 hashlib 的摘要校验示例，不是完整签名验证**：它无法证明发布者身份，攻击者可同时替换制品与摘要；生产应使用 minisign、GPG、Sigstore/cosign 等数字签名、公钥信任根、透明日志与来源证明（provenance）。

### 2.3 最小依赖与可追溯

本项目自身坚持“仅使用 Python 标准库、零第三方依赖”，从源头缩小供应链攻击面；示例依赖清单、版本号与漏洞编号均为合成教学素材。生产项目应锁定版本与哈希、生成 SBOM、审查许可证与来源、禁止运行期下载代码。

## 3. 实现流程讲解

1. **读取清单**：用 `parse_requirements` 解析 `requirements.txt`，得到规范化包名与版本约束；无版本裸包名不触发已知漏洞版本告警。
2. **规则匹配**：`audit_requirements` 遍历规则表，调用 `specifier_allows_vulnerable(specifier, fixed_version)` 判断是否可能安装受影响版本；命中即生成 `AuditFinding`（含包名、版本约束、CVE 编号、严重级别、修复版本与可读消息）。
3. **阻断或放行**：只要 findings 非空就阻断安装计划；全部升级到修复版本的清单应返回空列表并放行。`labs/supply_chain/dep_audit.py` 对比“直接接受已知漏洞版本安装”与“离线审计检出并阻断”，仅模拟安装计划，不联网、不执行 pip。
4. **制品完整性校验**：发布时用 `compute_file_digest` 生成摘要并以可信渠道分发；消费时用 `verify_file_digest` 与期望摘要比较，失败即拒绝使用。需要确认发布者身份时，进一步升级为数字签名验证。
5. **回归与审计**：依赖清单变更与制品摘要都应纳入版本控制与审计记录（可结合 `runtime/monitoring/audit_logger.py`）。

## 4. 上手

```bash
# 离线依赖审计：已知漏洞版本触发告警，修复版本不告警
python3 -c "from runtime.supply_chain import dep_audit; print([(f.package, f.advisory) for f in dep_audit.audit_requirements('requests==2.19.0')]); print(dep_audit.audit_requirements('requests==2.20.0'))"

# 制品摘要计算与校验（仅完整性示例，非完整签名验证）
python3 -c "from runtime.supply_chain import signature_check; d=signature_check.compute_digest(b'abc'); print(d, signature_check.verify_digest(b'abc', d), signature_check.verify_digest(b'x', d))"

# 相关单元测试
python3 -m unittest tests.test_identity_monitoring_supply.DepAuditTests tests.test_identity_monitoring_supply.SignatureCheckTests tests.test_guards.DepAuditTests -v
```
