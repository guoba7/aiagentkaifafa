"""命令行对话机器人（普通模式）。

用法：
    1. 复制 .env.example 为 .env 并填入真实 API Key
    2. python examples/llm/chat.py
    3. 输入 quit 退出
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

# 加载本脚本同目录下的 .env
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
print("命令行对话机器人（输入 quit 退出）")

while True:
    user_input = input("\n你：").strip()
    if not user_input:
        continue
    if user_input.lower() == "quit":
        break

    messages.append({"role": "user", "content": user_input})
    resp = client.chat.completions.create(model=MODEL, messages=messages)
    reply = resp.choices[0].message.content
    messages.append({"role": "assistant", "content": reply})
    print(f"AI：{reply}")
