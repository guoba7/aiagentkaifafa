# 07 · 供应链安全

> 对应实现：`runtime/supply_chain/`（`dep_audit.py`、`signature_check.py`）
> 对应实验：`labs/supply_chain/`（依赖漏洞审计）

## 1. 威胁模型

你的代码可能写得没问题，但**依赖**出问题一样致命：

- **已知漏洞依赖**：引入了带 CVE 的旧版本库（如旧版 `log4j`、`requests`、`urllib3`）。
- **恶意包**：名字近似（typosquatting）、被投毒的镜像、被篡改的发行包。
- **无签名/弱校验**：下载的依赖未校验完整性，传输途中或镜像源被替换。

## 2. 防御原理

### 2.1 依赖审计（dep_audit）
- 解析依赖清单（`requirements.txt` / `package.json`）。
- 与漏洞数据库比对（内置一份示例 CVE 表 + 可选 OSV API 查询），
  输出「依赖 → 版本 → 已知漏洞 → 修复建议」。
- 生成 **SBOM**（软件物料清单），明确「我们到底用了什么」。

### 2.2 签名校验（signature_check）
- 为发布物生成 **HMAC/哈希清单**，安装前校验一致性。
- 防传输/镜像篡改、防被替换为恶意版本。

## 3. 实现流程讲解

`dep_audit.py` 的核心：

```
audit(requirements_text)
  ├─ parse_requirements()      # 解析 name==version
  ├─ load_advisory_db()        # 内置 CVE 表（name → 受影响版本区间 → 描述）
  ├─ 逐依赖比对版本区间
  └─ 输出 findings[]（含修复建议），供 CI 阻断
```

版本区间用 `packaging` 风格的解析（本项目用纯标准库实现一个精简比较器，
避免引入 `packaging` 依赖）。

## 4. 上手

```bash
python3 -m unittest tests.test_guards -v
```

详细演示见 `labs/supply_chain/`。
