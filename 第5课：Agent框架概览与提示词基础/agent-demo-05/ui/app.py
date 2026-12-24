"""Streamlit 界面：对话 / 构建 agent / 提示词优化。

运行：.venv/bin/streamlit run ui/app.py
provider 由 .env 的 META_AGENT_PROVIDER 决定（默认 mock，无需 key）。
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from meta_agent import MetaAgent
from meta_agent.config import settings


@st.cache_resource
def get_agent() -> MetaAgent:
    return MetaAgent()


agent = get_agent()

st.set_page_config(page_title="Meta-Agent", layout="wide")
st.title("Meta-Agent（LangGraph 学习项目）")

with st.sidebar:
    st.subheader("运行状态")
    st.write(f"Provider：**{settings.provider}**")
    st.write(f"已注册 agent：{agent.list_agents() or '（空）'}")
    st.caption("提示：默认 mock 无需 key；改 .env 的 META_AGENT_PROVIDER 可切换 ollama/anthropic/openai")

tab_chat, tab_build, tab_optimize = st.tabs(["💬 对话", "🛠 构建 Agent", "🎯 提示词优化"])

# ---------- 对话 ----------
with tab_chat:
    st.subheader("多轮对话")
    if "thread_id" not in st.session_state:
        st.session_state.thread_id = "ui-demo"
    if "history" not in st.session_state:
        st.session_state.history = []

    for role, content in st.session_state.history:
        st.chat_message(role).write(content)

    if prompt := st.chat_input("输入消息（可用 /build ... 构建 agent）"):
        st.session_state.history.append(("user", prompt))
        st.chat_message("user").write(prompt)
        with st.chat_message("assistant"):
            reply = st.write_stream(agent.stream_chat(prompt, st.session_state.thread_id))
        st.session_state.history.append(("assistant", reply))

# ---------- 构建 Agent ----------
with tab_build:
    st.subheader("元代理：根据需求构建子 agent")
    requirement = st.text_input(
        "需求描述", placeholder="例如：帮我做一个技术文档翻译 agent"
    )
    if st.button("构建", key="build_btn"):
        if requirement:
            with st.spinner("生成规格中..."):
                spec = agent.build_agent(requirement)
            st.success(f"已构建「{spec.name}」（{spec.role}）")
            st.json(spec.model_dump())

    st.subheader("已注册 agent")
    names = agent.list_agents()
    if names:
        name = st.selectbox("选择 agent", names)
        user_input = st.text_input("给它发一条消息", key="agent_input")
        if st.button("调用", key="invoke_btn") and name and user_input:
            st.write(agent.invoke_agent(name, user_input))
    else:
        st.info("暂无已注册 agent，先在上方构建一个。")

# ---------- 提示词优化 ----------
with tab_optimize:
    st.subheader("提示词优化循环")
    base_prompt = st.text_area("基础提示词", value="把中文翻译成英文")
    task = st.text_input("任务描述", value="技术文档中译英")
    eval_set_text = st.text_area(
        "评测集（每行：输入 || 期望输出）",
        value="数据库索引 || Database index\n并发控制 || Concurrency control",
    )
    col1, col2 = st.columns(2)
    max_iter = col1.slider("最大迭代轮数", 1, 10, 3)
    n_candidates = col2.slider("每轮候选数", 1, 4, 2)

    if st.button("开始优化", key="opt_btn"):
        eval_set = []
        for line in eval_set_text.strip().splitlines():
            if "||" in line:
                inp, exp = line.split("||", 1)
                eval_set.append({"input": inp.strip(), "expected": exp.strip()})
        if not eval_set:
            st.warning("评测集为空，请按格式填写。")
        else:
            with st.spinner("优化中..."):
                result = agent.optimize_prompt(
                    base_prompt, task, eval_set,
                    max_iter=max_iter, threshold=0.0, n_candidates=n_candidates,
                )
            st.success(f"最优分数：{result['best_score']:.3f}")
            st.write("**最优提示词：**")
            st.code(result["best_prompt"])
            st.write("**收敛曲线：**")
            df = pd.DataFrame(
                [{"轮次": h["iteration"], "最优分数": h["best_score"]} for h in result["history"]]
            )
            st.line_chart(df.set_index("轮次"))
