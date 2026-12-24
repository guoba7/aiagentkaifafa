"""固定教学数据；不是生产订单，固定身份不代表生产认证。"""
ORDERS = [
    dict(id='O-101', tenant='t-a', user='u-1', product='降噪耳机', status='paid', amount_cents=29900),
    dict(id='O-102', tenant='t-a', user='u-1', product='有线耳机', status='paid', amount_cents=9900),
    dict(id='O-103', tenant='t-a', user='u-1', product='键盘', status='pending', amount_cents=15900),
    dict(id='O-201', tenant='t-a', user='u-2', product='别人的耳机', status='paid', amount_cents=99900),
    dict(id='O-301', tenant='t-b', user='u-1', product='其他租户耳机', status='paid', amount_cents=88800),
]
OFFICE = [
    dict(row=2, product='耳机销售', customer='示例客户甲', amount_yuan='299.00'),
    dict(row=3, product='键盘销售', customer='示例客户乙', amount_yuan='159.00'),
]
VERSION='lesson15-static-v1'

def local_search(keyword, status, limit):
    # 与MCP订单服务共用同一个只读实现，始终限制固定教学身份。
    rows=[dict(id=r['id'], product=r['product'], amount_cents=r['amount_cents'])
          for r in ORDERS if r['tenant']=='t-a' and r['user']=='u-1'
          and r['status']==status and keyword.strip().casefold() in r['product'].casefold()]
    return dict(items=rows[:limit], returned=min(len(rows),limit), truncated=len(rows)>limit,
                currency='CNY', amount_unit='cent', dataset_version=VERSION)
