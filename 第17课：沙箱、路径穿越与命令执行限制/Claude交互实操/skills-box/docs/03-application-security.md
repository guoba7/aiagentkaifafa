# 03 · 应用安全（注入类）

应用层最接近不可信输入。本域实验室位于 `labs/application/`，防护原语位于 `runtime/application/`，重点覆盖命令注入、SQL 注入、不安全上传与不安全反序列化四类注入/解析问题。

## 1. 威胁模型

- **命令注入**：把输入拼进 shell 字符串并 `shell=True` 执行，`;`、`|`、`&`、反引号、`$()`、重定向与换行等元字符可追加任意命令。
- **任意命令执行（RCE）**：未限制可执行程序，攻击者可运行解释器、读取文件或横向探测。
- **SQL 注入**：把输入拼接进 SQL 文本，注释符、恒真条件、堆叠查询与 `UNION SELECT` 等改变语句语义，造成条件绕过或数据泄露。
- **恶意上传**：原始文件名包含 `../` 写出上传目录，或把脚本改名为图片扩展名绕过检查。
- **不安全反序列化**：对不可信数据使用 pickle/yaml/marshal/shelve，在对象还原阶段触发代码执行。

保护对象包括：服务端 shell 会话、数据库查询语义、上传目录边界与反序列化解析器。

## 2. 防御原理

### 2.1 注入与命令白名单：`runtime/application/input_guard.py`

`detect_shell_injection(text)` 保守检测 shell 元字符（`;`、`|`、`&`、反引号、`$`、`>`、`<`、换行、回车、NUL）与危险命令（`sudo`、`rm -rf`、`dd`、`chmod`、`chown` 等）；`is_safe_command(cmd, allowlist)` 在检测通过后要求首个 token 与白名单完全相等，不做 basename、前缀或子串匹配。执行时使用参数数组并设置 `shell=False`。

### 2.2 SQL 检测与参数化：`runtime/application/sql_guard.py`

`detect_sql_injection(value)` 先规范化（转小写、压缩空白），再依次检出注释符（`--`、`#`、`/*`、`*/`）、恒真条件（`'1'='1'`、`1=1`）、堆叠查询（`; \w`）与危险关键字（`union`、`select`、`insert`、`update`、`delete`、`drop`、`alter`、`truncate`、`or`、`and`、`where`、`from`、`exec`、`execute`、`information_schema`），返回 `SqlDecision`。`parametrize_query(sql, params)` 演示参数化查询：SQL 保留 `?` 占位符、参数独立成元组返回，不真正执行数据库。规则检测只是纵深防御，参数化查询才是根本修复。

### 2.3 上传校验：`runtime/application/upload_guard.py`

`_ALLOWED` 定义扩展名到魔数映射：`.jpg -> \xff\xd8\xff`、`.png -> \x89PNG\r\n\x1a\n`、`.gif -> GIF87a/GIF89a`、`.pdf -> %PDF`、`.txt -> None`（无魔数，仅白名单）。`sanitize_filename` 去掉目录与危险字符并净化为 `[A-Za-z0-9._-]`；`sniff_mime(content, ext)` 校验魔数；`validate_upload(filename, content)` 依次完成文件名净化、扩展名白名单与魔数校验并返回 `UploadDecision`，拒绝时默认不放行。若需写入磁盘，再叠加 `fs_guard` 保证目标路径留在上传根目录内。

### 2.4 反序列化白名单：`runtime/application/deser_guard.py`

`safe_load(data, fmt)` 只允许 `fmt='json'`，对 `pickle`、`yaml`、`marshal`、`shelve` 显式拒绝，其它未知格式默认拒绝；对文本启发式扫描 `__import__`、`eval`、`exec`、`os.system`、`subprocess`、`__reduce__` 等危险特征。正常 JSON 返回 `DeserDecision(allowed=True, value=...)`，解码失败、命中特征或 JSON 解析异常均返回 `allowed=False` 与原因。

## 3. 实现流程讲解

1. **命令执行路径**：`labs/application/command_injection.py` 演示 `shell=True` 下 `;` 后的命令被执行；加固侧先由 `detect_shell_injection` 拦截，再把合法命令用 `shlex.split` 拆为参数数组、以 `shell=False` 执行。`rce.py` 进一步要求可执行文件命中 `is_safe_command` 白名单。
2. **SQL 查询路径**：`labs/application/sql_injection.py` 用内存 `sqlite3` 演示拼接 SQL 被 `' OR '1'='1` 绕过；加固侧使用 `?` 占位符与参数元组，注入串只作为字面量比较，正常口令仍可登录。
3. **上传路径**：`labs/application/upload.py` 演示原始文件名 `../escape.txt` 越界写出与 `shell.php` 绕过扩展名；加固侧使用扩展名白名单、`fs_guard.resolve_against_root` 规范化路径，并参考 `validate_upload` 做魔数校验。
4. **反序列化路径**：所有外部 JSON 输入先经 `safe_load`，拒绝危险格式与特征后再消费 `decision.value`，不调用 pickle/yaml 等危险加载器。
5. **统一结果协议**：每个实验室的 `vulnerable()` 复现攻击成功，`defended()` 验证防护生效，harness 按 `vuln.ok and defd.ok` 判定 PASS。

## 4. 上手

```bash
# 命令注入检测与白名单
python3 -c "from runtime.application import input_guard; print(input_guard.detect_shell_injection('ls; id'), input_guard.is_safe_command('echo ok', {'echo'}), input_guard.is_safe_command('echo ok; id', {'echo'}))"

# SQL 注入检测与参数化查询（不执行数据库）
python3 -c "from runtime.application import sql_guard; print(sql_guard.detect_sql_injection(\"' OR 1=1 --\")); print(sql_guard.parametrize_query('SELECT * FROM users WHERE name = ?', ['alice']))"

# 上传校验：合法 PNG 魔数放行，伪造内容拒绝
python3 -c "from runtime.application import upload_guard; print(upload_guard.validate_upload('../../a.png', bytes.fromhex('89504e470d0a1a0a'))); print(upload_guard.validate_upload('shell.php', b'GIF89a'))"

# 反序列化：JSON 放行，pickle 与危险特征拒绝
python3 -c 'from runtime.application import deser_guard; print(deser_guard.safe_load("{\"ok\": true}", "json")); print(deser_guard.safe_load("x", "pickle"))'

# 相关单元测试
python3 -m unittest tests.test_application_guards tests.test_guards.InputGuardTests -v
```
