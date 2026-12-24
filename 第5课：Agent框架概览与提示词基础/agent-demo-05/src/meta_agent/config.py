"""全局配置：从环境变量 / .env 读取。"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    # provider
    provider: str = os.getenv("META_AGENT_PROVIDER", "deepseek")

    # Anthropic
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    # OpenAI
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # DeepSeek（OpenAI 兼容接口）
    deepseek_api_key: str = os.getenv("DEEPSEEK_API_KEY", "")
    deepseek_model: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    # Ollama
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2")

    # 持久化
    checkpoint_db_path: str = os.getenv("META_AGENT_DB", "meta_agent.db")
    registry_path: str = os.getenv("META_AGENT_REGISTRY", "agents.json")

    # 提示词优化默认参数
    optimizer_max_iter: int = int(os.getenv("META_AGENT_OPT_MAX_ITER", "5"))
    optimizer_threshold: float = float(os.getenv("META_AGENT_OPT_THRESHOLD", "0.05"))
    optimizer_n_candidates: int = int(os.getenv("META_AGENT_OPT_N_CANDIDATES", "3"))


settings = Settings()
