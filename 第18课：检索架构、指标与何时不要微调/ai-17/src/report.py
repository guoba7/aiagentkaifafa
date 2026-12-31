"""生成自包含的 HTML 结果展示页（无外部依赖，可直接浏览器打开）。"""
import html as _html


def _esc(s) -> str:
    """HTML 转义，防止问句/文本里的 < > & 等破坏页面结构。"""
    return _html.escape(str(s), quote=True)


_CSS = """
body { font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
       margin: 24px; color: #1a1a1a; background: #fafafa; }
h1 { font-size: 22px; margin-bottom: 4px; }
.sub { color: #888; font-size: 13px; margin-bottom: 16px; }
.cards { display: flex; gap: 16px; flex-wrap: wrap; margin: 16px 0; }
.card { background: #fff; border: 1px solid #e5e5e5; border-radius: 10px;
        padding: 16px 20px; min-width: 150px; }
.card .k { font-size: 12px; color: #888; }
.card .v { font-size: 26px; font-weight: 700; margin-top: 4px; }
.card .v small { font-size: 14px; color: #999; font-weight: 400; }
.winner .v { color: #0a7d32; }
table { border-collapse: collapse; width: 100%; background: #fff;
        border: 1px solid #e5e5e5; border-radius: 10px; overflow: hidden; }
th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid #eee;
         font-size: 14px; vertical-align: top; }
th { background: #f5f5f5; font-weight: 600; }
tr.diff { background: #fff8e1; }
.hit { color: #0a7d32; font-weight: 700; }
.miss { color: #c62828; font-weight: 700; }
.qtext { max-width: 380px; }
.gold { color: #666; font-size: 12px; }
details summary { cursor: pointer; color: #555; font-size: 12px; }
.cols { display: flex; gap: 16px; margin-top: 6px; }
.cols > div { flex: 1; min-width: 0; }
.chunk { border: 1px solid #eee; border-radius: 6px; padding: 6px 8px;
         margin: 4px 0; font-size: 12px; }
.score { color: #1565c0; font-weight: 600; margin-right: 6px; }
.ver { color: #6a1b9a; margin-right: 6px; }
.sec { color: #888; }
.snip { color: #333; }
"""


def _render_top(top5) -> str:
    """把某策略的 top-5 块渲染成列表（含得分、chunkStrategyVersion、段落、片段）。"""
    items = []
    for t in top5:
        items.append(
            f'<div class="chunk"><span class="score">{t["score"]:.3f}</span>'
            f'<span class="ver">{_esc(t["version"])}</span>'
            f'<span class="sec">{_esc(",".join(t["sections"]))}</span><br>'
            f'<span class="snip">{_esc(t["snippet"])}</span></div>'
        )
    return "".join(items)


def render(results: dict, out_path: str) -> str:
    a = results["strategies"]["A"]
    b = results["strategies"]["B"]
    cmp = results["comparison"]

    rows = []
    for q in results["questions"]:
        ah = q["A"]["hit"]
        bh = q["B"]["hit"]
        # A/B 命中不一致的题高亮，便于一眼看到分块策略在哪几题上产生差异
        diff = ' class="diff"' if ah != bh else ""
        a_top = _render_top(q["A"]["top5"])
        b_top = _render_top(q["B"]["top5"])
        rows.append(
            f'<tr{diff}>'
            f'<td>{_esc(q["id"])}</td>'
            f'<td class="qtext">{_esc(q["text"])}</td>'
            f'<td class="gold">{_esc(", ".join(q["gold_sections"]))}</td>'
            f'<td class="{"hit" if ah else "miss"}">{"✓ 命中" if ah else "✗ 未命中"}</td>'
            f'<td class="{"hit" if bh else "miss"}">{"✓ 命中" if bh else "✗ 未命中"}</td>'
            f'<td><details><summary>top5 详情</summary>'
            f'<div class="cols"><div><b>A</b>{a_top}</div><div><b>B</b>{b_top}</div></div>'
            f'</details></td></tr>'
        )

    winner_text = cmp.get("winner_label", "无显著差异")
    winner_cls = "card winner" if (cmp["p"] < 0.05 and winner_text != "无显著差异") else "card"

    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>分块策略 A/B 评测结果</title>
<style>{_CSS}</style></head>
<body>
<h1>分块策略 A/B 评测结果</h1>
<div class="sub">真实问句 · recall@5 检索触发 · BM25 · 符号检验</div>

<div class="cards">
  <div class="card"><div class="k">A · {_esc(a["label"])}</div>
    <div class="v">{a["recall5"]:.3f}<small> {a["hits"]}/{a["total"]}</small></div></div>
  <div class="card"><div class="k">B · {_esc(b["label"])}</div>
    <div class="v">{b["recall5"]:.3f}<small> {b["hits"]}/{b["total"]}</small></div></div>
  <div class="{winner_cls}"><div class="k">胜负</div>
    <div class="v">{_esc(winner_text)}</div></div>
  <div class="card"><div class="k">A胜/B胜/平</div>
    <div class="v">{cmp["a_wins"]} / {cmp["b_wins"]} / {cmp["ties"]}</div></div>
  <div class="card"><div class="k">符号检验 p</div>
    <div class="v">{cmp["p"]:.4f}</div></div>
</div>

<table>
<thead><tr>
  <th>ID</th><th>问句</th><th>gold 段落</th><th>A</th><th>B</th><th>top5</th>
</tr></thead>
<tbody>
{''.join(rows)}
</tbody>
</table>
</body></html>"""

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return out_path
