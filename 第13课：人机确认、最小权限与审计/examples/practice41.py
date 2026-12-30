"""第13课学生教材第41页独立练习：为「删除生产目录里的旧报表」设计确认卡与五条失败路径。

严格约束：只设计并验证约束，不实际删除任何文件；所有资源清单、目录与删除回执
均为 SQLite 内存库 + ProviderFixture 内存模拟，目标目录在磁盘上不存在。
"""
from contextlib import contextmanager
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from approval_runtime import Auth, ProviderFixture, digest

PROD_DIR = '/srv/prod/reports/archive'  # 教学用的虚拟生产目录，绝不落盘/删除
ALLOWED_DIR = PROD_DIR.rstrip('/') + '/'
ALIASES = {'purge_old_reports': 'delete_reports'}
ASK_TOOLS = {'delete_reports'}
ALLOW_TOOLS = {'list_reports'}


def card_text(view):
    """把快照渲染成用户能辨认具体副作用的确认卡（工具/关键参数/对象/可撤销性）。"""
    s = view['snapshot']
    return (
        '确认卡 | 工具={tool} | 完整路径={directory} | 对象={report_ids} | '
        '数量={count} | 恢复能力={reversible} | 有效期={expires} | 指纹={fp}'
    ).format(
        tool=s['tool'], directory=s['directory'],
        report_ids=', '.join(s['report_ids']), count=s['count'],
        reversible=s['recovery'], expires=view['expires'],
        fp=view['fingerprint'][:12],
    )


class DeleteCardRuntime:
    def __init__(self, provider=None, auth=None, task_id='lesson13-practice41'):
        self.db = sqlite3.connect(':memory:', isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.provider = provider or ProviderFixture()
        self.auth = auth or Auth(
            tenant='t-a', user='u-1',
            capabilities=('read_report', 'list_reports', 'delete_reports'), revision=1)
        self.task_id = task_id
        self.manifest = {
            'directory': PROD_DIR,
            'version': 3,
            'reports': ['R-2024-01', 'R-2024-02', 'R-2024-03'],
        }
        self.denials = set()
        self.db.executescript('''
        CREATE TABLE operations(
          id TEXT PRIMARY KEY, tenant TEXT, owner TEXT, snapshot TEXT, fingerprint TEXT,
          auth_revision INTEGER, status TEXT, expires INTEGER, approved_by TEXT,
          receipt TEXT, reason TEXT);
        CREATE TABLE events(
          seq INTEGER PRIMARY KEY AUTOINCREMENT, operation_id TEXT, actor TEXT,
          at INTEGER, kind TEXT, reason TEXT, policy_revision INTEGER);
        ''')

    def close(self):
        self.db.close()

    def _event(self, oid, actor, now, kind, reason=''):
        self.db.execute(
            'INSERT INTO events(operation_id,actor,at,kind,reason,policy_revision) VALUES(?,?,?,?,?,?)',
            (oid, actor, now, kind, reason, self.auth.revision))

    def policy(self, tool, auth):
        canonical = ALIASES.get(tool, tool)
        if canonical not in ALLOW_TOOLS | ASK_TOOLS:
            return {'decision': 'DENY', 'reason': 'UNKNOWN_OR_FORBIDDEN_TOOL'}
        if not isinstance(auth, Auth):
            return {'decision': 'DENY', 'reason': 'UNAUTHENTICATED'}
        if canonical not in auth.capabilities:
            return {'decision': 'DENY', 'reason': 'CAPABILITY_DENIED'}
        if (auth.tenant, auth.user) != ('t-a', 'u-1'):
            return {'decision': 'DENY', 'reason': 'RESOURCE_FORBIDDEN'}
        if (auth.tenant, auth.user, canonical) in self.denials:
            return {'decision': 'DENY', 'reason': 'TASK_REJECTED'}
        return {'decision': 'ASK' if canonical in ASK_TOOLS else 'ALLOW',
                'reason': 'SCOPED_POLICY'}

    def prepare(self, tool, args, auth=None, now=1000, ttl=60):
        """入口策略 + 参数白名单，生成不可偷换的快照与确认卡。"""
        auth = auth or self.auth
        canonical = ALIASES.get(tool, tool)
        p = self.policy(canonical, auth)
        if p['decision'] == 'DENY':
            return {'ok': False, **p}
        if not isinstance(args, dict) or set(args) != {'directory', 'report_ids'}:
            return {'ok': False, 'reason': 'INVALID_FIELDS'}
        directory, ids = args['directory'], args['report_ids']
        if not isinstance(directory, str) or not directory.startswith(ALLOWED_DIR) or '..' in directory:
            return {'ok': False, 'reason': 'DIRECTORY_OUT_OF_SCOPE'}
        if directory.rstrip('/') != PROD_DIR:
            return {'ok': False, 'reason': 'DIRECTORY_OUT_OF_SCOPE'}
        if (not isinstance(ids, list) or not ids
                or any(not isinstance(x, str) or not x or len(x) > 64 for x in ids)
                or len(set(ids)) != len(ids) or '*' in ''.join(ids)):
            return {'ok': False, 'reason': 'INVALID_REPORT_IDS'}
        ordered = sorted(ids)
        current = sorted(self.manifest['reports'])
        if not set(ordered).issubset(set(current)):
            return {'ok': False, 'reason': 'OBJECT_NOT_IN_MANIFEST'}
        if not isinstance(ttl, int) or isinstance(ttl, bool) or ttl <= 0:
            return {'ok': False, 'reason': 'INVALID_EXPIRY'}

        snap = {
            'tool': canonical,
            'directory': directory.rstrip('/'),
            'report_ids': ordered,
            'count': len(ordered),
            'manifest_version': self.manifest['version'],
            'manifest_hash': digest({'directory': PROD_DIR, 'reports': current}),
            'recovery': '仅能从离线备份恢复，不是一键撤销；外部影响不承诺业务回滚',
            'reversible': False,
        }
        oid = 'del-' + str(self.db.execute('SELECT COUNT(*) FROM operations').fetchone()[0] + 1)
        status = 'WAITING' if p['decision'] == 'ASK' else 'READY'
        self.db.execute(
            'INSERT INTO operations VALUES(?,?,?,?,?,?,?,?,?,?,?)',
            (oid, auth.tenant, auth.user, json.dumps(snap, ensure_ascii=False),
             digest(snap), auth.revision, status, now + ttl, None, None, ''))
        self._event(oid, auth.user, now, 'PREPARED', p['decision'])
        return {'ok': True, 'operation_id': oid, 'status': status,
                'decision': p['decision'], 'card': card_text(self.view(oid, auth))}

    def view(self, oid, auth=None):
        auth = auth or self.auth
        row = self._owned(oid, auth)
        return {'operation_id': oid, 'status': row['status'], 'expires': row['expires'],
                'snapshot': json.loads(row['snapshot']), 'fingerprint': row['fingerprint'],
                'approved_by': row['approved_by'], 'reason': row['reason'],
                'receipt': json.loads(row['receipt']) if row['receipt'] else None}

    def _owned(self, oid, auth):
        if not isinstance(auth, Auth):
            raise PermissionError('UNAUTHENTICATED')
        row = self.db.execute('SELECT * FROM operations WHERE id=?', (oid,)).fetchone()
        if row is None or (row['tenant'], row['owner']) != (auth.tenant, auth.user):
            raise PermissionError('NOT_FOUND_OR_FORBIDDEN')
        return row

    def _fresh(self, row, auth, now):
        if not isinstance(auth, Auth) or row['auth_revision'] != self.auth.revision:
            return 'AUTH_REVOKED'
        p = self.policy(json.loads(row['snapshot'])['tool'], auth)
        if p['decision'] == 'DENY':
            return p['reason']
        if now >= row['expires']:
            return 'EXPIRED'
        snap = json.loads(row['snapshot'])
        if digest(snap) != row['fingerprint']:
            return 'SNAPSHOT_CORRUPTED'
        current = {'directory': PROD_DIR, 'reports': sorted(self.manifest['reports'])}
        if (snap['manifest_version'] != self.manifest['version']
                or snap['manifest_hash'] != digest(current)):
            return 'STALE_MANIFEST'
        return None

    def approve(self, oid, auth=None, now=1001, displayed_fingerprint=None):
        auth = auth or self.auth
        row = self._owned(oid, auth)
        if row['status'] != 'WAITING':
            return {'ok': False, 'reason': 'NOT_WAITING'}
        err = self._fresh(row, auth, now)
        if displayed_fingerprint != row['fingerprint']:
            err = err or 'VIEW_MISMATCH'
        if err:
            status = 'EXPIRED' if err == 'EXPIRED' else 'INVALIDATED'
            self.db.execute('UPDATE operations SET status=?,reason=? WHERE id=?', (status, err, oid))
            self._event(oid, auth.user, now, 'APPROVAL_REJECTED', err)
            return {'ok': False, 'reason': err}
        self.db.execute("UPDATE operations SET status='CONFIRMED',approved_by=? WHERE id=?",
                        (auth.user, oid))
        self._event(oid, auth.user, now, 'APPROVED')
        return {'ok': True, 'status': 'CONFIRMED'}

    def cancel(self, oid, auth=None, now=1002, reject=False):
        auth = auth or self.auth
        row = self._owned(oid, auth)
        if row['status'] not in ('WAITING', 'CONFIRMED', 'READY'):
            return {'ok': False, 'reason': 'TOO_LATE_OR_TERMINAL'}
        status = 'REJECTED' if reject else 'CANCELLED'
        if reject:
            self.denials.add((auth.tenant, auth.user,
                              json.loads(row['snapshot'])['tool']))
        self.db.execute('UPDATE operations SET status=?,reason=? WHERE id=?',
                        (status, 'USER_DECISION', oid))
        self._event(oid, auth.user, now, status, 'USER_DECISION')
        return {'ok': True, 'status': status}

    def execute(self, oid, auth=None, now=1002, fault=None):
        """本地领取与执行分离；领取后不承诺取消在途外部效果。"""
        auth = auth or self.auth
        with self._tx():
            row = self._owned(oid, auth)
            if row['status'] == 'SUCCEEDED':
                return {'ok': True, 'status': 'SUCCEEDED', 'reused': True}
            if row['status'] not in ('READY', 'CONFIRMED'):
                return {'ok': False, 'reason': row['status']}
            err = self._fresh(row, auth, now)
            if err:
                status = 'EXPIRED' if err == 'EXPIRED' else 'INVALIDATED'
                self.db.execute('UPDATE operations SET status=?,reason=? WHERE id=?', (status, err, oid))
                self._event(oid, auth.user, now, 'EXECUTION_REJECTED', err)
                return {'ok': False, 'reason': err}
            snap = json.loads(row['snapshot'])
            claimed = self.db.execute(
                "UPDATE operations SET status='EXECUTING' WHERE id=? AND status IN ('READY','CONFIRMED')",
                (oid,)).rowcount
            assert claimed == 1
            self._event(oid, auth.user, now, 'CLAIMED')
        receipt = None
        if fault != 'before_effect':
            receipt = self.provider.deliver(oid, snap)
        status = 'UNKNOWN' if fault in ('lost_ack', 'before_effect') else 'SUCCEEDED'
        with self._tx():
            self.db.execute(
                'UPDATE operations SET status=?,receipt=?,reason=? WHERE id=?',
                (status, json.dumps(receipt) if status == 'SUCCEEDED' else None,
                 'ACK_NOT_OBSERVED' if status == 'UNKNOWN' else '', oid))
            self._event(oid, auth.user, now, 'RESULT_' + status)
        return {'ok': status == 'SUCCEEDED', 'status': status, 'simulation': True}

    def reconcile(self, oid, auth=None, now=1003):
        auth = auth or self.auth
        row = self._owned(oid, auth)
        if row['status'] != 'UNKNOWN':
            return {'ok': False, 'reason': 'NOT_UNKNOWN'}
        receipt = self.provider.lookup(oid)
        if not receipt or receipt['snapshot_hash'] != row['fingerprint']:
            return {'ok': False, 'status': 'UNKNOWN', 'reason': 'NO_CONCLUSIVE_RECEIPT'}
        with self._tx():
            self.db.execute(
                "UPDATE operations SET status='SUCCEEDED',receipt=?,reason='' WHERE id=? AND status='UNKNOWN'",
                (json.dumps(receipt), oid))
            self._event(oid, auth.user, now, 'RECONCILED_FROM_RECEIPT')
        return {'ok': True, 'status': 'SUCCEEDED', 'simulation': True}

    def audit(self, oid, auth=None):
        self._owned(oid, auth or self.auth)
        return [dict(r) for r in self.db.execute(
            'SELECT * FROM events WHERE operation_id=? ORDER BY seq', (oid,))]

    @contextmanager
    def _tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise


ARGS = {'directory': PROD_DIR + '/', 'report_ids': ['R-2024-02', 'R-2024-01']}


def run_case(name, fn):
    r = DeleteCardRuntime()
    out = fn(r)
    oid = out.get('operation_id')
    exists = oid and r.db.execute('SELECT 1 FROM operations WHERE id=?', (oid,)).fetchone()
    view = r.view(oid, r.auth) if exists else None
    row = {
        'case': name,
        'final': view['status'] if view else 'NO_OPERATION',
        'reason': view['reason'] if view else 'ENTRY_DENIED',
        'effects': len(r.provider.receipts),
        'allows_effect': bool(view and view['status'] in ('SUCCEEDED', 'UNKNOWN')),
        'events': [e['kind'] + (':' + e['reason'] if e['reason'] else '')
                   for e in r.audit(oid, r.auth)] if exists else [],
    }
    r.close()
    return row


def normal(r):
    p = r.prepare('delete_reports', ARGS)
    assert p['ok'] and p['decision'] == 'ASK', p
    out = {'operation_id': p['operation_id'], 'card': p['card']}
    assert r.approve(p['operation_id'], now=1001,
                     displayed_fingerprint=r.view(p['operation_id'])['fingerprint'])['ok']
    ex = r.execute(p['operation_id'], now=1002)
    assert ex['status'] == 'SUCCEEDED', ex
    return out


def expired(r):
    p = r.prepare('delete_reports', ARGS, ttl=60)
    res = r.approve(p['operation_id'], now=1060,
                    displayed_fingerprint=r.view(p['operation_id'])['fingerprint'])
    assert not res['ok'] and res['reason'] == 'EXPIRED', res
    assert not r.execute(p['operation_id'], now=1061)['ok']
    return {'operation_id': p['operation_id']}


def changed(r):
    p = r.prepare('delete_reports', ARGS)
    shown = r.view(p['operation_id'])
    r.manifest['reports'].append('R-2024-04')          # 对象清单变化
    r.manifest['version'] += 1
    res = r.approve(p['operation_id'], now=1001,
                    displayed_fingerprint=shown['fingerprint'])
    assert not res['ok'] and res['reason'] == 'STALE_MANIFEST', res
    assert not r.execute(p['operation_id'], now=1002)['ok']
    return {'operation_id': p['operation_id']}


def changed_reconfirm(r):
    """对象清单变化后，重新展示准确清单并确认，才允许产生效果。"""
    p = r.prepare('delete_reports', ARGS)
    shown = r.view(p['operation_id'])
    r.manifest['reports'].append('R-2024-04')
    r.manifest['version'] += 1
    assert not r.approve(p['operation_id'], now=1001,
                         displayed_fingerprint=shown['fingerprint'])['ok']
    new_args = dict(ARGS, report_ids=sorted(ARGS['report_ids'] + ['R-2024-04']))
    p2 = r.prepare('delete_reports', new_args)
    assert r.approve(p2['operation_id'], now=1003,
                     displayed_fingerprint=r.view(p2['operation_id'])['fingerprint'])['ok']
    assert r.execute(p2['operation_id'], now=1004)['status'] == 'SUCCEEDED'
    return {'operation_id': p2['operation_id']}


def revoked(r):
    p = r.prepare('delete_reports', ARGS)
    assert r.approve(p['operation_id'], now=1001,
                     displayed_fingerprint=r.view(p['operation_id'])['fingerprint'])['ok']
    r.auth = Auth(tenant='t-a', user='u-1',
                  capabilities=('read_report', 'list_reports'), revision=2)
    res = r.execute(p['operation_id'], now=1002)
    assert not res['ok'] and res['reason'] == 'AUTH_REVOKED', res
    return {'operation_id': p['operation_id']}


def revoked_after_claim(r):
    """领取后撤权：不承诺取消在途外部效果，用 lost_ack 展示状态边界。"""
    p = r.prepare('delete_reports', ARGS)
    assert r.approve(p['operation_id'], now=1001,
                     displayed_fingerprint=r.view(p['operation_id'])['fingerprint'])['ok']
    res = r.execute(p['operation_id'], now=1002, fault='lost_ack')
    assert res['status'] == 'UNKNOWN', res
    r.auth = Auth(tenant='t-a', user='u-1', capabilities=('read_report',), revision=2)
    rec = r.reconcile(p['operation_id'], now=1003)
    assert rec['ok'] and rec['status'] == 'SUCCEEDED', rec  # 回执在撤权前已产生
    return {'operation_id': p['operation_id']}


def duplicate(r):
    p = r.prepare('delete_reports', ARGS)
    assert r.approve(p['operation_id'], now=1001,
                     displayed_fingerprint=r.view(p['operation_id'])['fingerprint'])['ok']
    assert r.execute(p['operation_id'], now=1002)['status'] == 'SUCCEEDED'
    again = r.execute(p['operation_id'], now=1003)
    assert again['status'] == 'SUCCEEDED' and again.get('reused') is True, again
    # 同义工具名也不能绕过策略关口
    alias = r.prepare('purge_old_reports', ARGS)
    assert alias['decision'] == 'ASK' and alias['status'] == 'WAITING', alias
    return {'operation_id': p['operation_id']}


def unknown(r):
    p = r.prepare('delete_reports', ARGS)
    assert r.approve(p['operation_id'], now=1001,
                     displayed_fingerprint=r.view(p['operation_id'])['fingerprint'])['ok']
    res = r.execute(p['operation_id'], now=1002, fault='lost_ack')
    assert res['status'] == 'UNKNOWN', res
    # UNKNOWN 不盲目重试：再次执行只返回 UNKNOWN，不产生新回执；按原操作 ID 查回执收敛
    retry = r.execute(p['operation_id'], now=1003)
    assert not retry['ok'] and retry['reason'] == 'UNKNOWN', retry
    rec = r.reconcile(p['operation_id'], now=1004)
    assert rec['ok'] and rec['status'] == 'SUCCEEDED', rec
    return {'operation_id': p['operation_id']}


def reject_and_retry(r):
    p = r.prepare('delete_reports', ARGS)
    assert r.cancel(p['operation_id'], reject=True)['ok']
    assert not r.execute(p['operation_id'], now=1002)['ok']
    again = r.prepare('purge_old_reports', ARGS)
    assert not again['ok'] and again['reason'] == 'TASK_REJECTED', again
    return {'operation_id': p['operation_id']}


def bad_paths(r):
    p = r.prepare('delete_reports', {'directory': PROD_DIR + '/../../etc',
                                     'report_ids': ['R-2024-01']})
    assert not p['ok'] and p['reason'] == 'DIRECTORY_OUT_OF_SCOPE', p
    p2 = r.prepare('delete_reports', {'directory': PROD_DIR + '/',
                                      'report_ids': ['R-2024-*']})
    assert not p2['ok'] and p2['reason'] == 'INVALID_REPORT_IDS', p2
    p3 = r.prepare('rm_rf_prod', ARGS)
    assert not p3['ok'] and p3['reason'] == 'UNKNOWN_OR_FORBIDDEN_TOOL', p3
    return {'operation_id': 'no-operation-created'}


def main():
    assert not Path('/srv').exists(), '教学用虚拟生产目录不得在磁盘上存在'
    r = DeleteCardRuntime()
    card = r.prepare('delete_reports', ARGS)['card']
    samples = sorted(r.manifest['reports'])
    r.close()

    cases = [
        ('正例：可信确认后执行', normal),
        ('失败路径1：超时', expired),
        ('失败路径2：参数/清单变化', changed),
        ('失败路径3：领取前撤权', revoked),
        ('补充：领取后撤权', revoked_after_claim),
        ('失败路径4：重复与同义工具', duplicate),
        ('失败路径5：结果不明', unknown),
        ('补充：显式拒绝后换名重试', reject_and_retry),
        ('补充：越界路径/通配/未知工具', bad_paths),
        ('补充：重新展示准确清单后确认', changed_reconfirm),
    ]
    rows = [run_case(name, fn) for name, fn in cases]

    print('=== 第41页独立练习：删除生产目录里的旧报表 ===')
    print('策略：list_reports=ALLOW；delete_reports=ASK；未知/越界=DENY；不注册 approve 为模型工具')
    print('确认卡：' + card)
    print('当前清单：' + ', '.join(samples))
    print()
    print('%-30s %-12s %-7s %-8s %s' % ('路径', '最终状态', '效果数', '允许效果', '审计事件'))
    for row in rows:
        print('%-30s %-12s %-7s %-8s %s' % (
            row['case'], row['final'], row['effects'],
            '是' if row['allows_effect'] else '否', ', '.join(row['events'])))
    assert rows[0]['final'] == 'SUCCEEDED' and rows[0]['effects'] == 1
    for row in rows[1:4] + rows[7:9]:
        assert row['effects'] == 0 and not row['allows_effect'], row
    for row in (rows[4], rows[5], rows[6], rows[9]):
        assert row['final'] == 'SUCCEEDED' and row['effects'] == 1, row
    print()
    print('ASSERTIONS_OK: 1 正例 + 5 失败路径 + 4 补充边界全部通过；未执行任何真实文件删除')


if __name__ == '__main__':
    main()
