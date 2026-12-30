# 第13课：人机确认、最小权限与审计

先打开 [**第13课_交互教材.html**](./第13课_交互教材.html)；学生使用 [**第13课_学生教材.html**](./第13课_学生教材.html)。两者均为44页、单文件离线教材，支持翻页、连续阅读、深浅主题、减少动效、案例弹窗和实验回放。课堂主线90分钟，上下各45分钟；讨论和练习已包含，段间休息另计。

配套重制版视频分上下两段，分别为24分39.1秒、25分05.4秒。视频覆盖44镜、308段讲解，练习处可暂停思考并运行Notebook。课堂90分钟包含讨论与动手练习，视频播放时长与课堂总时长分别计算。

解压完整视频资料包后，打开根目录的 [**第13课_自学入口.html**](./第13课_自学入口.html) 播放视频、查看字幕与章节；完整讲解稿见根目录“第13课_重制版完整讲稿.md”（在完整视频资料包中，当前学习包未收录）。当前目录的自学入口页可直接跳转上下段视频，但其字幕 `.srt` 与章节 `.md` 链接需解压完整视频资料包后才会生效；只解压配套学习资料时，本目录的教材、Notebook 与示例代码仍可单独使用。

## 文件导航（点击打开，新页面）

### 入口与教材

- [**第13课_交互教材.html**](./第13课_交互教材.html) — 课堂投屏 / 讲师交互教材（44 页）
- [**第13课_学生教材.html**](./第13课_学生教材.html) — 学生版离线教材（44 页）
- [**第13课_自学入口.html**](./第13课_自学入口.html) — 视频上下段、字幕与章节入口
- [**终端交互实操文档.md**](./终端交互实操文档.md) — 第 41 页独立练习（确认卡与五条失败路径）与第 14 页 ipynb 弹窗主题修复的真实终端验证

### 示例代码

- [**approval_runtime.py**](./examples/approval_runtime.py) — 审批、最小权限、幂等领取与审计的本地教学运行时
- [**test_approval_runtime.py**](./examples/test_approval_runtime.py) — 运行时单元测试
- [**practice41.py**](./examples/practice41.py) — 第 41 页独立练习：为「删除生产目录里的旧报表」设计确认卡与五条失败路径（仅内存模拟，不删除真实文件）

### 四份 Notebook

- [**01_policy_and_confirmation.ipynb**](./notebooks/01_policy_and_confirmation.ipynb) — 策略与确认卡
- [**02_snapshot_and_expiry.ipynb**](./notebooks/02_snapshot_and_expiry.ipynb) — 快照与过期
- [**03_idempotency_and_unknown.ipynb**](./notebooks/03_idempotency_and_unknown.ipynb) — 幂等与 UNKNOWN
- [**04_audit_and_regression.ipynb**](./notebooks/04_audit_and_regression.ipynb) — 审计与回归

### 教学数据与校验记录

- [**第13课_课件内容源.json**](./data/第13课_课件内容源.json)
- [**文件校验清单.json**](./data/文件校验清单.json)
- [**交付与检查记录.json**](./data/交付与检查记录.json)
- [**课表衔接与覆盖.json**](./data/课表衔接与覆盖.json)
- [**交互实验实际结果.json**](./data/交互实验实际结果.json)

## 与前后课衔接

第12课：用户只要草稿，外部资料不能签发外发授权。第13课：由用户明确新增发送任务，完善确认界面、执行策略与证据。第14课：MCP服务端、工具资源与排障，沿用这些业务关口。不同于另一个“面试精讲课”系列的第13节。

## Python 3.11

四份Notebook均自含公共代码，可以单本拷走；用Python 3.11内核按顺序运行，只依赖标准库。公共代码可折叠，不用课堂逐行背诵。

脚本运行（Windows 与 macOS/Linux 任选对应写法，仅需 Python 3.11 标准库）：
```bash
# Windows
py -3.11 examples/approval_runtime.py
py -3.11 -m unittest discover -s examples -p "test*.py" -v

# macOS / Linux（本机已安装 Python 3.11 时）
python3.11 examples/approval_runtime.py
python3.11 -m unittest discover -s examples -p "test*.py" -v
```

## 本地代码演示的保证范围

- 身份与确认入口是可信测试夹具，不实现真实登录、Web请求保护或生产审批UI；不要把approve注册成模型工具。
- 操作与事件用SQLite保存；变化中的资源、分组和授权版本仍是单实例教学夹具，尚非跨进程生产授权存储。
- 本地事务验证条件领取与领取审计的共同提交。外部提供方在事务之外，不能因此保证跨系统恰好一次。
- ProviderFixture明确模拟幂等与回执查询，内存状态不跨重启保存；真实适配器必须核验自身契约。
- 领取前撤权/取消可阻断；领取后不承诺取消在途外部效果。未实现完整租约、崩溃恢复或全套状态迁移运维。
- UNKNOWN不盲目重试；匹配正向回执才收敛，查不到不证明未执行。
- 审计只演示关键字段最小化与执行前失败停止，未实现生产访问控制、远程保全、防篡改存储或全套告警。
- 付款、删除与生产发布用于策略和界面设计，不连接这些服务；全部收件人为.invalid保留域，报告为教学数据。

## 官方参考

- https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- https://www.sqlite.org/lang_transaction.html

核对日期：2026-10-30。具体场景、程序和镜头为原创教学设计；不引用课堂通过数作为真实模型防御率或生产可靠性证明。
