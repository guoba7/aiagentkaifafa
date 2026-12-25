# 03 · 应用安全（注入类）

> 对应实现：`runtime/application/`（`input_guard.py`、`sql_guard.py`、`upload_guard.py`、`deser_guard.py`）
> 对应实验：`labs/application/`（命令注入、SQL 注入、RCE、文件上传）

## 1. 威胁模型

应用层的注入漏洞根因是**把不可信数据当作代码/指令执行**：

| 漏洞 | 根因 | 典型 payload |
|---|---|---|
| 命令注入 | 拼接字符串后交给 shell | `; rm -rf /`、`$(whoami)`、`` `id` ``、`\|`、`&&` |
| SQL 注入 | 拼接字符串后交给 SQL 引擎 | `' OR '1'='1'--`、`' UNION SELECT ...` |
| 代码注入/RCE | 把输入交给 `eval`/`exec`/模板引擎 | `__import__('os').system(...)` |
| 文件上传 | 信任文件名/类型/内容 | `shell.php`、图片马、双重扩展名 |
| 反序列化 | 反序列化不可信字节流触发代码 | pickle gadget、`__reduce__` |

## 2. 防御原理

### 2.1 命令注入（input_guard）
- **首选**：完全避免拼接 shell，使用参数列表（`subprocess.run([...], shell=False)`）。
- **兜底**：对输入做**白名单**校验（只允许 `[A-Za-z0-9._-]`），并检测 shell 元字符。

### 2.2 SQL 注入（sql_guard）
- **首选**：参数化查询（`?` 占位符 + 参数列表），把数据与代码彻底分离。
- **兜底**：检测危险模式——SQL 关键字（`UNION`、`OR`、`DROP`）、注释符（`--`、`#`、`/*`）、
  恒真条件（`'1'='1'`）、堆叠查询（`;`）。

### 2.3 文件上传（upload_guard）
三重校验：**扩展名白名单 → MIME 类型 → 魔数（magic bytes）嗅探**，
并对文件名做净化（去路径、去危险字符、重命名）。

### 2.4 反序列化（deser_guard）
- 禁止对不可信数据使用 `pickle`/`yaml.load`。
- 若必须：用安全格式（`json`）+ 类型白名单 + 签名校验。

## 3. 实现流程讲解

`sql_guard.py` 的检测流水线：

```
detect_sql_injection(value)
  ├─ 归一化（大小写、连续空白）
  ├─ 扫描注释符 / 恒真条件 / 堆叠分号
  ├─ 关键字匹配（UNION/SELECT/OR/AND/DROP/…）
  └─ 命中任一模式 → 返回阻断 + 命中原因
```

`upload_guard.py` 的校验流水线：

```
validate_upload(filename, content)
  ├─ sanitize_filename()       # 去掉路径/目录/危险字符
  ├─ ext_allowlist()           # 扩展名白名单
  ├─ sniff_mime(content)       # 读魔数判断真实类型
  └─ 扩展名 ↔ 魔数一致才放行
```

## 4. 上手

```bash
# 单测里覆盖了各 guard 的典型 payload，可单独跑：
python3 -m unittest tests.test_guards -v
```

详细攻击与拦截见 `labs/application/` 四个实验室。
