# 02 · 调用大模型 API（DeepSeek）

目标：拿到 API Key，跑通第一个「调用大模型」的 Hello World，并做一个命令行对话工具。

---

## 1. 申请 API Key

1. 打开 [DeepSeek 开放平台](https://platform.deepseek.com/)，注册登录。
2. 进入「API Keys」→「创建 API Key」，复制保存（形如 `sk-xxxx`）。
3. **Key 只会显示一次，务必存好。**

> 计费：DeepSeek 按 token 计费，很便宜（几块钱能用很久），新手充 10 块够玩。

---

## 2. 管理 API Key（重要：绝不硬编码）

**错误示范**——把 key 直接写进代码：

```python
api_key = "sk-abcdefg123456"   # ❌ 提交到 git 就泄露了
```

**正确做法**——用环境变量：

```bash
# 方式一：临时设置（当前终端有效）
export DEEPSEEK_API_KEY="sk-你的key"

# 方式二：写进 .env 文件，用 python-dotenv 加载（推荐）
```

`examples/llm/.env.example` 模板：

```bash
# 复制成 .env，然后填入真实 key
DEEPSEEK_API_KEY=sk-你的key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

复制并填写：

```bash
cp examples/llm/.env.example examples/llm/.env
# 用编辑器打开 .env，填入真实 key
```

> `.env` 文件里放着密钥，**不要提交到 git**（课程里 `.gitignore` 已忽略它）。

---

## 3. 安装依赖

```bash
pip install -r requirements.txt
```

会装上 `openai`（DeepSeek 兼容 OpenAI 协议，用官方 SDK 最省事）和 `python-dotenv`（读 `.env`）。

---

## 4. Hello World：第一次调用

核心概念——**OpenAI 兼容协议**：

- `base_url`：API 服务地址（DeepSeek 是 `https://api.deepseek.com`）
- `model`：模型名（DeepSeek 是 `deepseek-chat`）
- `messages`：对话内容，是一个列表，每条是 `{"role": ..., "content": ...}`

| role | 含义 |
|------|------|
| `system` | 设定 AI 的角色/行为（可选） |
| `user` | 用户说的话 |
| `assistant` | AI 之前的回复（用于多轮上下文） |

跑通它（`examples/llm/chat.py` 的简化版）：

```python
from openai import OpenAI

client = OpenAI(
    api_key="sk-你的key",        # 或用环境变量，见 chat.py
    base_url="https://api.deepseek.com",
)

resp = client.chat.completions.create(
    model="deepseek-chat",
    messages=[
        {"role": "system", "content": "你是一个有帮助的助手。"},
        {"role": "user", "content": "用一句话介绍你自己"},
    ],
)

print(resp.choices[0].message.content)
```

运行：

```bash
python examples/llm/chat.py
```

看到 AI 的回复，就说明你的第一个「大模型 Hello World」跑通了 🎉

---

## 5. 多轮对话（带上历史）

把之前每一轮的 `user` / `assistant` 都追加进 `messages` 列表，AI 就有记忆了：

```python
messages = []
while True:
    user_input = input("你：")
    messages.append({"role": "user", "content": user_input})
    resp = client.chat.completions.create(
        model="deepseek-chat", messages=messages
    )
    reply = resp.choices[0].message.content
    messages.append({"role": "assistant", "content": reply})
    print(f"AI：{reply}")
```

这正是 `examples/llm/chat.py` 干的事——一个命令行对话机器人，`quit` 退出。

---

## 6. 流式输出（stream）

普通调用要等整段生成完才返回；**流式**是边生成边吐字，像打字机一样，体验更好：

```python
resp = client.chat.completions.create(
    model="deepseek-chat",
    messages=messages,
    stream=True,               # 开启流式
)

for chunk in resp:             # 逐块读取
    delta = chunk.choices[0].delta.content
    if delta:
        print(delta, end="", flush=True)
```

运行：`python examples/llm/chat_stream.py`

**示例**：`examples/llm/chat.py`（普通）、`examples/llm/chat_stream.py`（流式）

---

## 7. 参数速查

| 参数 | 作用 | 常用值 |
|------|------|--------|
| `model` | 模型名 | `deepseek-chat`（对话）/ `deepseek-reasoner`（推理） |
| `messages` | 对话列表 | 见上文 |
| `temperature` | 随机性，0~2，越高越发散 | 0.7（聊天）/ 0（要稳定） |
| `max_tokens` | 最多生成的 token 数 | 默认够用，长回答可调大 |
| `stream` | 是否流式 | `True` / `False` |

---

## 8. 练习

1. **改 system 提示词**：让 AI 扮演一个「只会说冷笑话的机器人」，跑 `chat.py` 试试。
2. **改 temperature**：分别设 0 和 1.5，问同一个问题，观察回答风格差异。
3. **做一个翻译工具**：写 `translate.py`，从命令行读入一句话和目标语言，输出翻译结果（提示：在 messages 里用 system 设定「你是翻译」）。

> 答案/思路参考：练习 3 的完整实现见 `examples/llm/` 下自行扩展，核心就是「拼 messages + 一次 create 调用」。

---

## 9. 常见坑

- **401 报错**：API Key 没写对 / 没加载（检查 `.env` 是否复制并填了真实 key）。
- **`openai` 包找不到**：没 `pip install -r requirements.txt`，或没激活虚拟环境。
- **连不上 / 超时**：检查网络；国内一般能直连 `api.deepseek.com`。
- **`.env` 没生效**：确认文件在 `examples/llm/` 下、名字就是 `.env`，且代码里 `load_dotenv()` 的路径指向它。

---

## 课程结语

到这里你已经能：

- ✅ 建虚拟环境、装依赖、跑脚本
- ✅ 用 Python 写变量/容器/函数/类/异步
- ✅ 调用 DeepSeek API，做一个命令行对话机器人

下一步建议：把 `chat.py` 改造成你真正想要的小工具（翻译、代码 review、文案生成…），「会用 API」到「做出东西」只差一个你自己的 idea。
