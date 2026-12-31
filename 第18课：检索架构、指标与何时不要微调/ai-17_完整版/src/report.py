"""生成自包含的 HTML 结果展示页（单策略门禁 / A/B 对比两种视图）。"""
import html as _html


def _esc(s) -> str:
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
.gate-pass { border-left: 4px solid #0a7d32; }
.gate-fail { border-left: 4px solid #c62828; }
.gate-pass .v { color: #0a7d32; }
.gate-fail .v { color: #c62828; }
table { border-collapse: collapse; width: 100%; background: #fff;
        border: 1px solid #e5e5e5; border-radius: 10px; overflow: hidden; }
th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid #eee;
         font-size: 14px; vertical-align: top; }
th { background: #f5f5f5; font-weight: 600; }
tr.diff { background: #fff8e1; }
.hit { color: #0a7d32; font-weight: 700; }
.miss { color: #c62828; font-weight: 700; }
.faith-low { color: #c62828; font-weight: 700; }
.qtext { max-width: 340px; }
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


def _fmt_pct(v) -> str:
    return f"{v:.3f}" if v is not None else "-"


def _render_top(top5) -> str:
    items = []
    for t in top5:
        items.append(
            f'<div class="chunk"><span class="score">{t["score"]:.3f}</span>'
            f'<span class="ver">{_esc(t["version"])}</span>'
            f'<span class="sec">{_esc(",".join(t["sections"]))}</span><br>'
            f'<span class="snip">{_esc(t["snippet"])}</span></div>'
        )
    return "".join(items)


def _render_single(results) -> str:
    s = results["strategy"]
    m = results["metrics"]
    gate = results.get("gate", {})

    def gate_cls(name):
        item = gate.get(name)
        if not item:
            return "card"
        return "card gate-pass" if item["pass"] else "card gate-fail"

    overall = gate.get("passed")
    overall_cls = "card gate-pass" if overall else "card gate-fail"
    overall_txt = "PASS" if overall else "FAIL"

    rows = []
    for q in results["questions"]:
        f = q["faithfulness"]
        f_cls = "faith-low" if f is not None and f < 0.75 else ""
        rows.append(
            f'<tr>'
            f'<td>{_esc(q["id"])}</td>'
            f'<td class="qtext">{_esc(q["text"])}</td>'
            f'<td class="gold">{_esc(", ".join(q["gold_sections"]))}</td>'
            f'<td class="{"hit" if q["hit"] else "miss"}">{"✓" if q["hit"] else "✗"}</td>'
            f'<td class="{f_cls}">{_fmt_pct(f)}</td>'
            f'<td><details><summary>top5 详情</summary>{_render_top(q["top5"])}</details></td>'
            f'</tr>'
        )

    cards = f'''
  <div class="card"><div class="k">生产策略</div>
    <div class="v" style="font-size:16px">{_esc(s["label"])}</div></div>
  <div class="card"><div class="k">召回 recall@5</div>
    <div class="v">{_fmt_pct(m["recall"])}<small> {m["hits"]}/{m["total"]}</small></div></div>
  <div class="card"><div class="k">忠实度 faithfulness</div>
    <div class="v">{_fmt_pct(m["faithfulness"])}</div></div>
  <div class="{gate_cls('recall')}"><div class="k">门禁 · 召回 ≥ {_esc(results['thresholds']['recall'])}</div>
    <div class="v">{_fmt_pct(m["recall"])}</div></div>
  <div class="{gate_cls('faithfulness')}"><div class="k">门禁 · 忠实度 ≥ {_esc(results['thresholds']['faithfulness'])}</div>
    <div class="v">{_fmt_pct(m["faithfulness"])}</div></div>
  <div class="{overall_cls}"><div class="k">总判定</div>
    <div class="v">{overall_txt}</div></div>'''

    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>分块策略评测 · 质量门禁</title>
<style>{_CSS}</style></head>
<body>
<h1>分块策略评测 · 质量门禁</h1>
<div class="sub">生产策略 · BM25 检索 top-5 · 召回@5 + 忠实度 · CI 门禁</div>
<div class="cards">{cards}</div>
<table>
<thead><tr><th>ID</th><th>问句</th><th>gold 段落</th><th>召回命中</th><th>忠实度</th><th>top5</th></tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
</body></html>'''


def _render_compare(results) -> str:
    a = results["strategies"]["A"]
    b = results["strategies"]["B"]
    cmp = results["comparison"]

    rows = []
    for q in results["questions"]:
        ah = q["A"]["hit"]
        bh = q["B"]["hit"]
        diff = ' class="diff"' if ah != bh else ""
        a_top = _render_top(q["A"]["top5"])
        b_top = _render_top(q["B"]["top5"])
        rows.append(
            f'<tr{diff}>'
            f'<td>{_esc(q["id"])}</td>'
            f'<td class="qtext">{_esc(q["text"])}</td>'
            f'<td class="gold">{_esc(", ".join(q["gold_sections"]))}</td>'
            f'<td class="{"hit" if ah else "miss"}">{"✓" if ah else "✗"}</td>'
            f'<td class="{"hit" if bh else "miss"}">{"✓" if bh else "✗"}</td>'
            f'<td>{_fmt_pct(q["A"]["faithfulness"])}</td>'
            f'<td>{_fmt_pct(q["B"]["faithfulness"])}</td>'
            f'<td><details><summary>top5 详情</summary>'
            f'<div class="cols"><div><b>A</b>{a_top}</div><div><b>B</b>{b_top}</div></div>'
            f'</details></td></tr>'
        )

    winner_text = cmp.get("winner_label", "无显著差异")
    winner_cls = "card winner" if (cmp["p"] < 0.05 and cmp["winner_label"] not in (None, "无显著差异")) else "card"

    cards = f'''
  <div class="card"><div class="k">A · {_esc(a["label"])}</div>
    <div class="v">{_fmt_pct(a["recall"])}<small> 召回 {a["hits"]}/{a["total"]}</small></div>
    <div class="k" style="margin-top:4px">忠实度 {_fmt_pct(a["faithfulness"])}</div></div>
  <div class="card"><div class="k">B · {_esc(b["label"])}</div>
    <div class="v">{_fmt_pct(b["recall"])}<small> 召回 {b["hits"]}/{b["total"]}</small></div>
    <div class="k" style="margin-top:4px">忠实度 {_fmt_pct(b["faithfulness"])}</div></div>
  <div class="{winner_cls}"><div class="k">胜负</div>
    <div class="v">{_esc(winner_text)}</div></div>
  <div class="card"><div class="k">A胜/B胜/平</div>
    <div class="v">{cmp["a_wins"]} / {cmp["b_wins"]} / {cmp["ties"]}</div></div>
  <div class="card"><div class="k">符号检验 p</div>
    <div class="v">{cmp["p"]:.4f}</div></div>'''

    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>分块策略 A/B 对比</title>
<style>{_CSS}</style></head>
<body>
<h1>分块策略 A/B 对比</h1>
<div class="sub">真实问句 · BM25 检索 top-5 · 召回@5 + 忠实度 · 符号检验</div>
<div class="cards">{cards}</div>
<table>
<thead><tr>
  <th>ID</th><th>问句</th><th>gold 段落</th><th>A 命中</th><th>B 命中</th><th>A 忠实度</th><th>B 忠实度</th><th>top5</th>
</tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
</body></html>'''


def render(results: dict, out_path: str) -> str:
    html = _render_single(results) if "metrics" in results else _render_compare(results)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return out_path
