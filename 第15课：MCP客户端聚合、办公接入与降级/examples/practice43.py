"""第43页随堂练习：加入第三个知识库服务；先写目录预期与路由，再复用聚合器扩展。"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aggregator import Aggregator, user_message
from kb_contract import KBInput

# 目录预期（先写测试）与显式白名单配置；orders 的权限与结果口径一字不改。
EXPECTED_ROUTES = frozenset({
    'orders.search_records', 'office.search_records', 'kb.search_records',
})
SERVICES = ('orders', 'office', 'kb')
CONTRACTS = {'kb': KBInput}


def title(text):
    print('\n=== ' + text + ' ===')


async def main():
    title('0. 先写目录预期与路由，再扩展白名单与连接配置')
    print('预期路由:', sorted(EXPECTED_ROUTES))
    print('服务列表:', SERVICES, '| 新增严格合同:', sorted(CONTRACTS),
          '| orders 仍用 OrderInput / local_search，未修改权限和结果口径')

    async with Aggregator(services=SERVICES, contracts=CONTRACTS) as app:
        assert frozenset(app.routes) == EXPECTED_ROUTES, '目录与预期不一致'
        assert app.health == {s: 'connected' for s in SERVICES}
        print('连接状态:', app.health)
        for key in sorted(app.routes):
            meta = app.routes[key]
            print('  ', key, '->', meta['original'], '| required:', meta['inputSchema']['required'])

        title('1. 两个正例（统一入口 + 显式前缀）')
        pos1 = await app.search('kb', {'query': '订单', 'top_k': 2})
        assert pos1['ok'] and pos1['source'] == 'kb' and not pos1['degraded']
        assert len(pos1['data']['items']) == 2
        assert all({'title', 'snippet', 'citation_id'} <= set(x) for x in pos1['data']['items'])
        print('正例1 search(kb, 订单):', json.dumps(
            {'source': pos1['source'], 'items': pos1['data']['items'],
             'returned': pos1['data']['returned'], 'truncated': pos1['data']['truncated']},
            ensure_ascii=False))

        pos2 = await app.call('kb.search_records', {'query': '耳机', 'top_k': 2, 'doc_id': 'KB-002'})
        assert pos2['ok'] and pos2['data']['items'][0]['citation_id'] == 'KB-002'
        print('正例2 call(kb.search_records, doc_id=KB-002):', json.dumps(
            {'source': pos2['source'], 'items': pos2['data']['items'],
             'access': pos2['data']['access'], 'allowlist_only': pos2['data']['allowlist_only']},
            ensure_ascii=False))

        title('2. 两个非法输入（严格整数 + 拒绝任意路径），业务调用零增量')
        for label, args in [
            ('top_k字符串', {'query': '耳机', 'top_k': '2'}),
            ('任意路径字段', {'query': '耳机', 'path': '../../etc/passwd'}),
        ]:
            before = app.business_calls
            r = await app.call('kb.search_records', args)
            assert not r['ok'] and r['error']['code'] == 'INPUT_INVALID'
            assert app.business_calls == before
            print(label, '->', json.dumps(r['error'], ensure_ascii=False),
                  '| business_calls_delta:', app.business_calls - before)

        title('3. 一个服务离线样本（只关 kb，orders/office 不受影响）')
        await app.disconnect('kb')
        offline = await app.call('kb.search_records', {'query': '订单', 'top_k': 2})
        assert offline['error']['code'] == 'SERVICE_UNAVAILABLE'
        assert offline['error']['source'] == 'kb'
        print('kb离线 ->', json.dumps(offline, ensure_ascii=False), '| 用户提示:', user_message(offline))
        still = await app.search('office', {'query': '耳机', 'top_k': 2})
        assert still['ok'] and still['source'] == 'office'
        print('office 仍可用:', still['ok'], still['source'], '| 健康状态:', app.health)

        title('4. 旧测试回归：命名冲突 / Schema拒绝 / 来源 / 降级')
        before = app.business_calls
        ambiguous = await app.call('search_records', {})
        assert ambiguous['error']['code'] == 'TOOL_NAME_AMBIGUOUS'
        assert len(ambiguous['error']['candidates']) == 3
        assert app.business_calls == before
        print('裸名歧义 ->', json.dumps(ambiguous['error'], ensure_ascii=False),
              '| business_calls_delta:', app.business_calls - before,
              '| 用户提示:', user_message(ambiguous))

        before = app.business_calls
        schema = await app.call('orders.search_records', {'keyword': '耳机', 'status': 'paid', 'limit': 1000})
        assert schema['error']['code'] == 'INPUT_INVALID' and app.business_calls == before
        print('orders上限越界 ->', json.dumps(schema['error'], ensure_ascii=False),
              '| business_calls_delta:', app.business_calls - before)

        order = await app.search('orders', {'query': '耳机', 'top_k': 2})
        assert order['ok'] and order['source'] == 'orders'
        assert [x['id'] for x in order['data']['items']] == ['O-101', 'O-102']
        assert [x['amount_cents'] for x in order['data']['items']] == [29900, 9900]
        print('orders来源与权限口径 ->', json.dumps(
            {'source': order['source'], 'items': order['data']['items'],
             'currency': order['data']['currency'], 'amount_unit': order['data']['amount_unit']},
            ensure_ascii=False))

        office = await app.search('office', {'query': '耳机', 'top_k': 2})
        assert office['ok'] and office['normalized']['items'][0]['amount_cents'] == 29900
        print('office金额适配 ->', json.dumps(office['normalized'], ensure_ascii=False))

        await app.disconnect('orders')
        fallback = await app.search('orders', {'query': '耳机', 'top_k': 2})
        assert fallback['ok'] and fallback['degraded'] and fallback['source'] == 'local_readonly'
        assert fallback['data'] == order['data']
        print('orders离线降级 ->', fallback['source'], '| degraded:', fallback['degraded'],
              '| data_equal_to_online:', fallback['data'] == order['data'])

    title('5. 资源清理')
    assert app.tasks == {} and app.sessions == {}, '上下文退出后仍有残留会话'
    print('清理完成: tasks =', app.tasks, '| sessions =', app.sessions, '| health =', app.health)
    print('\nPASS 第43页随堂练习与全部旧测试回归')


if __name__ == '__main__':
    asyncio.run(main())
