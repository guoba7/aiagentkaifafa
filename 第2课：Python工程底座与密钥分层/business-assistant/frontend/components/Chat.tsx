"use client";

// 客户端组件（"use client" 标记）：因为要用 fetch + ReadableStream 读取 SSE 流、
// 以及 useState 管理交互状态，这些只能在浏览器端运行。

import { useEffect, useState } from "react";

// 单条消息：role 区分用户/助手，content 为正文。
type Msg = { role: "user" | "assistant"; content: string };

// 待确认的写操作：后端 pending_action 事件下发的数据。
type PendingAction = { thread_id: string; tool: string; args: Record<string, unknown> } | null;

// 领域（外壳）清单项。
type Domain = { name: string; title: string };

// 后端地址：构建期由 NEXT_PUBLIC_API_URL 注入（见 Dockerfile），本地开发默认 8000。
const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function Chat() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [meta, setMeta] = useState("");
  // 外壳切换：领域清单 + 当前选中领域。
  const [domains, setDomains] = useState<Domain[]>([]);
  const [domain, setDomain] = useState("consulting");
  // 写操作确认：待确认动作，出现时渲染「确认/取消」按钮。
  const [pending, setPending] = useState<PendingAction>(null);

  // 启动时拉取领域清单，填充外壳切换下拉。
  useEffect(() => {
    fetch(`${API_URL}/domains`)
      .then((r) => r.json())
      .then((list: Domain[]) => {
        setDomains(list);
        if (list.length) setDomain(list[0].name);
      })
      .catch(() => {});
  }, []);

  // 发送消息：POST /chat 并以 SSE 方式逐段读取流式响应。
  async function send() {
    const question = input.trim();
    if (!question || streaming) return;

    setInput("");
    setStreaming(true);
    setMeta("");
    setPending(null);
    setMessages((m) => [
      ...m,
      { role: "user", content: question },
      { role: "assistant", content: "" },
    ]);

    try {
      const res = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, domain }),
      });
      if (!res.body) throw new Error("响应无 body");

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        let idx: number;
        while ((idx = buf.indexOf("\n\n")) !== -1) {
          const raw = buf.slice(0, idx);
          buf = buf.slice(idx + 2);
          handleSse(raw);
        }
      }
    } catch (e: unknown) {
      setMeta(`请求失败：${e instanceof Error ? e.message : String(e)}`);
    } finally {
      setStreaming(false);
    }
  }

  // 确认/取消写操作：POST /confirm 恢复后端被 interrupt 暂停的图运行。
  async function decide(approved: boolean) {
    if (!pending) return;
    const threadId = pending.thread_id;
    setPending(null);
    setStreaming(true);
    setMeta("");
    try {
      const res = await fetch(`${API_URL}/confirm`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ thread_id: threadId, approved }),
      });
      if (!res.body) throw new Error("响应无 body");
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        let idx: number;
        while ((idx = buf.indexOf("\n\n")) !== -1) {
          const raw = buf.slice(0, idx);
          buf = buf.slice(idx + 2);
          handleSse(raw);
        }
      }
    } catch (e: unknown) {
      setMeta(`请求失败：${e instanceof Error ? e.message : String(e)}`);
    } finally {
      setStreaming(false);
    }
  }

  // 解析一条 SSE 消息，按事件名分发处理。
  function handleSse(raw: string) {
    let event = "message";
    let data = "";
    for (const line of raw.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data += line.slice(5).trim();
    }
    if (!data) return;
    let payload: any;
    try {
      payload = JSON.parse(data);
    } catch {
      return;
    }

    if (event === "token") {
      const text = String(payload.text ?? "");
      setMessages((m) => {
        const next = [...m];
        const last = next[next.length - 1];
        next[next.length - 1] = { ...last, content: last.content + text };
        return next;
      });
    } else if (event === "context") {
      setMeta(`检索到 ${payload.count} 条上下文`);
    } else if (event === "pending_action") {
      // 写操作待确认：记录 thread_id，渲染确认/取消按钮。
      setPending({
        thread_id: payload.thread_id,
        tool: payload.tool,
        args: payload.args,
      });
      setMeta(`检测到写操作「${payload.tool}」，请确认是否执行`);
    } else if (event === "done") {
      const status = payload.status ? ` · ${payload.status}` : "";
      setMeta(
        `TTFB ${payload.ttfb_ms}ms · 总耗时 ${payload.total_ms}ms${status} · run ${String(payload.run_id).slice(0, 8)}`
      );
    } else if (event === "error") {
      setMeta(`错误：${payload.message}`);
    }
  }

  return (
    <div className="container">
      <header className="header">
        <h1>业务助手</h1>
        <span className="badge">RAG · DeepSeek · pgvector · LangGraph</span>
        {/* 外壳切换下拉：咨询 ↔ 销售（第 8 课） */}
        <select
          className="domain-select"
          value={domain}
          onChange={(e) => setDomain(e.target.value)}
          disabled={streaming}
        >
          {domains.map((d) => (
            <option key={d.name} value={d.name}>
              {d.title}
            </option>
          ))}
        </select>
      </header>

      <div className="messages">
        {messages.length === 0 && (
          <p className="hint">输入问题开始对话，例如「你们的咨询流程是怎样的？」</p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            <div className="bubble">{m.content || "…"}</div>
          </div>
        ))}
      </div>

      {meta && <div className="meta">{meta}</div>}

      {/* 写操作确认条：出现待确认动作时渲染（第 3 课 human-in-the-loop） */}
      {pending && (
        <div className="confirmbar">
          <span>执行「{pending.tool}」？</span>
          <button className="confirm" onClick={() => decide(true)}>确认</button>
          <button className="cancel" onClick={() => decide(false)}>取消</button>
        </div>
      )}

      <div className="inputbar">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") send();
          }}
          placeholder="输入问题，回车发送"
          disabled={streaming}
        />
        <button onClick={send} disabled={streaming}>
          {streaming ? "生成中…" : "发送"}
        </button>
      </div>
    </div>
  );
}
