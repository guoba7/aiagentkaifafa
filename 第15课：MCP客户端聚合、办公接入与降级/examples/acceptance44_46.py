"""第44页验收数字收口 + 第46页课后交付证据链。"""
import asyncio
import importlib.metadata as md
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aggregator import Aggregator, user_message
from kb_contract import KBInput
from dataset15 import VERSION

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ('orders', 'office', 'kb')
CONTRACTS = {'kb': KBInput}


def title(text):
    print('\n=== ' + text + ' ===')


def html_checks():
    """真实扫描HTML页数、按钮与本地链接，不把教学样本当性能基准。"""
    pages = {}
    local_links = {}
    buttons = {}
    broken = []
    for name in ('打开学习.html', '第15课_学生教材.html'):
        text = (ROOT / name).read_text(encoding='utf-8')
        pages[name] = len(re.findall(r'<section[^>]*\bid="slide-\d+"', text))
        buttons[name] = len(re.findall(r'<button\b', text))
        hrefs = [unquote(h) for h in re.findall(r'href="([^"]+)"', text)
                 if not h.startswith(('http://', 'https://', '#', 'javascript:', 'data:'))]
        missing = [h for h in hrefs if not (ROOT / h.split('#')[0].split('?')[0]).exists()]
        local_links[name] = len(hrefs)
        broken += [(name, h) for h in missing]
    return dict(pages=pages, pages_total=sum(pages.values()),
                buttons=buttons, local_links=local_links, broken=broken)


async def main():
    title('0. 可复现环境版本（第44页要求）')
    print('Python:', sys.version.split()[0], '| 可执行文件:', sys.executable)
    print('mcp SDK:', md.version('mcp'), '| pydantic:', md.version('pydantic'),
          '| 教学数据版本:', VERSION)
    print('说明: 数字来自本机真实运行，教学样本不作为性能基准。')

    title('1. 第44页验收数字收口：三服务、三路由、四实验 + 一随堂练习')
    html = html_checks()
    print('HTML页数:', html['pages'], '| 合计:', html['pages_total'])
    print('HTML按钮数:', html['buttons'], '| 本地链接数:', html['local_links'],
          '| 失效本地链接:', html['broken'])
    assert not html['broken'] and html['pages']['第15课_学生教材.html'] == 48
    print('原基线: 两服务 / 两路由 / 四份Notebook实验；第43页练习扩展后: 三服务 / 三路由 / 四实验 + 一练习')

    async with Aggregator(services=SERVICES, contracts=CONTRACTS) as app:
        assert set(app.routes) == {'orders.search_records', 'office.search_records', 'kb.search_records'}
        print('服务数:', len(app.health), sorted(app.health))
        print('路由数:', len(app.routes), sorted(app.routes))
        print('合同数:', len(app.contracts), sorted(app.contracts), '| 均继承 Contract(extra=forbid, strict=True)')
        for key in sorted(app.routes):
            meta = app.routes[key]
            print('  ', key, '-> original:', meta['original'], '| required:', meta['inputSchema']['required'])

        title('2. 第46页证据链 A：解释一次成功')
        print('链路: orders前缀 -> 原工具名 -> 授权记录 -> 来源')
        print('  前缀路由:', 'orders.search_records', '| 原工具名:', app.routes['orders.search_records']['original'])
        ok = await app.call('orders.search_records', {'keyword': '耳机', 'status': 'paid', 'limit': 2})
        assert ok['ok'] and ok['source'] == 'orders' and not ok['degraded']
        assert [x['id'] for x in ok['data']['items']] == ['O-101', 'O-102']
        print('  授权记录: tenant=t-a, user=u-1, status=paid（local_search固定教学身份，不跨用户/租户）')
        print('  来源与结果:', json.dumps(
            {'source': ok['source'], 'tool': ok['tool'], 'degraded': ok['degraded'],
             'elapsed_ms': ok['elapsed_ms'], 'items': ok['data']['items'],
             'currency': ok['data']['currency'], 'amount_unit': ok['data']['amount_unit']},
            ensure_ascii=False))
        print('  用户提示:', user_message(ok))

        title('3. 第46页证据链 B：解释一次停止')
        print('链路: 裸名歧义 -> 零调用 -> 追问')
        before = app.business_calls
        stopped = await app.call('search_records', {})
        delta = app.business_calls - before
        assert stopped['error']['code'] == 'TOOL_NAME_AMBIGUOUS' and delta == 0
        print('  停止结果:', json.dumps(stopped, ensure_ascii=False))
        print('  business_calls_delta:', delta, '| 用户提示:', user_message(stopped))
        print('  追问示例: 请明确查询订单、办公台账还是知识库资料？')

    title('4. 资源清理与明确未覆盖项')
    assert app.tasks == {} and app.sessions == {}
    print('上下文退出: tasks =', app.tasks, '| sessions =', app.sessions)
    print('未覆盖: 语言模型自主选工具准确性、提示注入、真实企业平台OAuth/ACL、')
    print('        远程网络/代理/TLS故障、生产压力容量与多人并发权限体系。')


if __name__ == '__main__':
    asyncio.run(main())
