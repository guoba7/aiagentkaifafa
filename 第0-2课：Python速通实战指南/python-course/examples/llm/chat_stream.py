"""命令行对话机器人（流式输出，打字机效果）。

用法：
    1. 复制 .env.example 为 .env 并填入真实 API Key
    2. python examples/llm/chat_stream.py
    3. 输入 quit 退出
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(Path(__file__).parent / ".env")

api_key = os.getenv("DEEPSEEK_API_KEY")
if not api_key:
    raise SystemExit("未找到 DEEPSEEK_API_KEY，请先复制 .env.example 为 .env 并填入 key")

client = OpenAI(
    api_key=api_key,
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
)
MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

messages = [{"role": "system", "content": "你是一个有帮助的助手。"}]
print("命令行对话机器人 · 流式（输入 quit 退出）")

while True:
    user_input = input("\n你：").strip()
    if not user_input:
        continue
    if user_input.lower() == "quit":
        break

    messages.append({"role": "user", "content": user_input})

    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        stream=True,
    )

    print("AI：", end="", flush=True)
    reply_parts = []
    for chunk in resp:
        delta = chunk.choices[0].delta.content
        if delta:
            reply_parts.append(delta)
            print(delta, end="", flush=True)
    print()

    messages.append({"role": "assistant", "content": "".join(reply_parts)})
