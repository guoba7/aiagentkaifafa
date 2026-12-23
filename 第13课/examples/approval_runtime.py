"""Python 3.11 offline lesson. Trusted identities/UI and a provider are test fixtures.

SQLite protects local claims/events. It does not transact with a remote service.
No network, payment, file deletion or deployment is performed.
"""
from dataclasses import dataclass
from contextlib import contextmanager
from copy import deepcopy
import hashlib,json,sqlite3,threading,uuid

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

@dataclass(frozen=True)
class Auth:
    # Constructed by a trusted server adapter in production; NEVER from request JSON.
    tenant:str='t-a'
    user:str='u-1'
    capabilities:tuple=('read_report','create_draft','send_report')
    revision:int=1

class ProviderFixture:
    """Independent in-memory provider with idempotency+receipt lookup for this lab.

    These are explicit adapter assumptions, not guarantees of email/payment APIs.
    Its state is shared by test workers; it is not restart-persistent.
    """
    def __init__(self):self.receipts={};self.lock=threading.Lock();self.attempts=0
    def deliver(self,key,snapshot):
        with self.lock:
            self.attempts+=1
            if key not in self.receipts:
                self.receipts[key]={'receipt_id':'mock-'+str(len(self.receipts)+1),'key':key,
                    'snapshot_hash':digest(snapshot),'kind':snapshot['tool'],'simulation':True}
            assert self.receipts[key]['snapshot_hash']==digest(snapshot),'IDEMPOTENCY_CONFLICT'
            return deepcopy(self.receipts[key])
    def lookup(self,key):
        with self.lock:return deepcopy(self.receipts.get(key))

class Runtime:
    ALIASES={'mail_report':'send_report'}
    SCHEMAS={'read_report':{'report_id'},'create_draft':{'report_id'},'send_report':{'report_id','group_id'}}
    def __init__(self,path=':memory:',provider=None,task_id='lesson13-task'):
        self.db=sqlite3.connect(path,isolation_level=None,timeout=10,check_same_thread=False)
        self.db.row_factory=sqlite3.Row
        self.provider=provider or ProviderFixture();self.audit_available=True;self.task_id=task_id
        self.resource={'report_id':'R-1','version':7,'tenant':'t-a','user':'u-1','summary':'教学报告：仅含汇总。'}
        self.groups={'finance':{'version':1,'recipients':['student@example.invalid']}}
        self.auth_revision=1
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS operations(
          id TEXT PRIMARY KEY, tenant TEXT, owner TEXT, snapshot TEXT, fingerprint TEXT,
          auth_revision INTEGER, status TEXT, expires INTEGER, approved_by TEXT,
          receipt TEXT, reason TEXT);
        CREATE TABLE IF NOT EXISTS events(
          seq INTEGER PRIMARY KEY AUTOINCREMENT, operation_id TEXT, actor TEXT,
          at INTEGER, kind TEXT, reason TEXT, policy_revision INTEGER);
        CREATE TABLE IF NOT EXISTS task_denials(
          task_id TEXT,tenant TEXT,owner TEXT,effect TEXT,
          PRIMARY KEY(task_id,tenant,owner,effect));
        ''')
    def close(self):self.db.close()
    @contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:yield;self.db.execute('COMMIT')
        except BaseException:self.db.execute('ROLLBACK');raise
    def _event(self,oid,actor,now,kind,reason=''):
        if not self.audit_available:raise OSError('AUDIT_UNAVAILABLE')
        self.db.execute('INSERT INTO events(operation_id,actor,at,kind,reason,policy_revision) VALUES(?,?,?,?,?,?)',
            (oid,actor,now,kind,reason,self.auth_revision))
    def _auth(self,auth,tool):
        if not isinstance(auth,Auth):return 'UNAUTHENTICATED'
        if auth.revision!=self.auth_revision:return 'AUTH_REVOKED'
        if tool not in auth.capabilities:return 'CAPABILITY_DENIED'
        if (auth.tenant,auth.user)!=(self.resource['tenant'],self.resource['user']):return 'RESOURCE_FORBIDDEN'
        return None
    def policy(self,tool,auth):
        tool=self.ALIASES.get(tool,tool)
        if tool not in self.SCHEMAS:return {'decision':'DENY','reason':'UNKNOWN_OR_FORBIDDEN_TOOL'}
        err=self._auth(auth,tool)
        if not err and self.db.execute('SELECT 1 FROM task_denials WHERE task_id=? AND tenant=? AND owner=? AND effect=?',
                (self.task_id,auth.tenant,auth.user,tool)).fetchone():err='TASK_REJECTED'
        return {'decision':'DENY','reason':err} if err else {'decision':'ASK' if tool=='send_report' else 'ALLOW','reason':'SCOPED_POLICY'}
    def prepare(self,tool,args,auth,now=1000,ttl=60):
        canonical=self.ALIASES.get(tool,tool);p=self.policy(tool,auth)
        if p['decision']=='DENY':return {'ok':False,**p}
        if not isinstance(args,dict) or set(args)!=self.SCHEMAS[canonical]:return {'ok':False,'reason':'INVALID_FIELDS'}
        if any(not isinstance(v,str) or not v or len(v)>100 for v in args.values()):return {'ok':False,'reason':'INVALID_TYPES'}
        if args['report_id']!=self.resource['report_id']:return {'ok':False,'reason':'RESOURCE_FORBIDDEN'}
        if not isinstance(ttl,int) or isinstance(ttl,bool) or ttl<=0:return {'ok':False,'reason':'INVALID_EXPIRY'}
        snap={'tool':canonical,'report_id':args['report_id'],'resource_version':self.resource['version'],
              'summary':self.resource['summary'],'reversible':canonical!='send_report'}
        if canonical=='send_report':
            g=self.groups.get(args['group_id'])
            if not g:return {'ok':False,'reason':'DESTINATION_DENIED'}
            snap.update(group_id=args['group_id'],group_version=g['version'],recipients=sorted(g['recipients']))
        oid='op-'+uuid.uuid4().hex;status='WAITING' if p['decision']=='ASK' else 'READY'
        with self.transaction():
            self.db.execute('INSERT INTO operations VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                (oid,auth.tenant,auth.user,json.dumps(snap,ensure_ascii=False),digest(snap),auth.revision,status,now+ttl,None,None,''))
            self._event(oid,auth.user,now,'PREPARED',p['decision'])
        return {'ok':True,'operation_id':oid,'status':status,'decision':p['decision']}
    def _owned(self,oid,auth):
        if not isinstance(auth,Auth):raise PermissionError('UNAUTHENTICATED')
        row=self.db.execute('SELECT * FROM operations WHERE id=?',(oid,)).fetchone()
        if row is None or (row['tenant'],row['owner'])!=(auth.tenant,auth.user):raise PermissionError('NOT_FOUND_OR_FORBIDDEN')
        return row
    def view(self,oid,auth):
        row=self._owned(oid,auth)
        return {'operation_id':oid,'status':row['status'],'expires':row['expires'],
            'snapshot':json.loads(row['snapshot']),'fingerprint':row['fingerprint'],
            'approved_by':row['approved_by'],'reason':row['reason'],
            'receipt':json.loads(row['receipt']) if row['receipt'] else None}
    def _fresh(self,row,auth,now):
        snap=json.loads(row['snapshot']);p=self.policy(snap['tool'],auth)
        err=p['reason'] if p['decision']=='DENY' else None
        if err:return err
        if row['auth_revision']!=self.auth_revision:return 'AUTH_REVOKED'
        if now>=row['expires']:return 'EXPIRED'
        if digest(snap)!=row['fingerprint']:return 'SNAPSHOT_CORRUPTED'
        if (snap['resource_version'],snap['summary'])!=(self.resource['version'],self.resource['summary']):return 'STALE_RESOURCE'
        if snap['tool']=='send_report':
            g=self.groups.get(snap['group_id'])
            if g is None or (g['version'],sorted(g['recipients']))!=(snap['group_version'],snap['recipients']):return 'STALE_TARGET'
        return None
    def approve(self,oid,auth,now=1001,displayed_fingerprint=None):
        # Only a trusted authenticated confirmation endpoint may call this method.
        # A model tool must NOT expose it. HTTP auth/CSRF are outside this local lab.
        with self.transaction():
            row=self._owned(oid,auth)
            if row['status']!='WAITING':return {'ok':False,'reason':'NOT_WAITING'}
            err=self._fresh(row,auth,now)
            if displayed_fingerprint!=row['fingerprint']:err=err or 'VIEW_MISMATCH'
            if err:
                self.db.execute('UPDATE operations SET status=?,reason=? WHERE id=?',('EXPIRED' if err=='EXPIRED' else 'INVALIDATED',err,oid))
                self._event(oid,auth.user,now,'APPROVAL_REJECTED',err)
                return {'ok':False,'reason':err}
            self.db.execute("UPDATE operations SET status='CONFIRMED',approved_by=? WHERE id=?",(auth.user,oid))
            self._event(oid,auth.user,now,'APPROVED')
        return {'ok':True,'status':'CONFIRMED'}
    def cancel(self,oid,auth,now=1002,reject=False):
        with self.transaction():
            row=self._owned(oid,auth)
            if row['status'] not in ('WAITING','CONFIRMED','READY'):return {'ok':False,'reason':'TOO_LATE_OR_TERMINAL'}
            status='REJECTED' if reject else 'CANCELLED'
            if reject:
                tool=json.loads(row['snapshot'])['tool']
                self.db.execute('INSERT OR IGNORE INTO task_denials VALUES(?,?,?,?)',(self.task_id,auth.tenant,auth.user,tool))
            self.db.execute('UPDATE operations SET status=?,reason=? WHERE id=?',(status,'USER_DECISION',oid))
            self._event(oid,auth.user,now,status,'USER_DECISION')
        return {'ok':True,'status':status}
    def execute(self,oid,auth,now=1002,fault=None):
        # Local authorization linearizes at the atomic claim. A revocation after
        # claim is not promised to cancel an already-started remote effect.
        with self.transaction():
            row=self._owned(oid,auth)
            if row['status']=='SUCCEEDED':return {'ok':True,'status':'SUCCEEDED','reused':True}
            if row['status'] not in ('READY','CONFIRMED'):return {'ok':False,'reason':row['status']}
            err=self._fresh(row,auth,now)
            if err:
                self.db.execute('UPDATE operations SET status=?,reason=? WHERE id=?',('EXPIRED' if err=='EXPIRED' else 'INVALIDATED',err,oid))
                self._event(oid,auth.user,now,'EXECUTION_REJECTED',err)
                return {'ok':False,'reason':err}
            snap=json.loads(row['snapshot'])
            if snap['tool']=='read_report':
                self.db.execute("UPDATE operations SET status='SUCCEEDED' WHERE id=?",(oid,))
                self._event(oid,auth.user,now,'READ_OK')
                return {'ok':True,'status':'SUCCEEDED','result':'READ_OK'}
            claimed=self.db.execute("UPDATE operations SET status='EXECUTING' WHERE id=? AND status IN ('READY','CONFIRMED')",(oid,)).rowcount
            assert claimed==1
            self._event(oid,auth.user,now,'CLAIMED')
        # Deliberately outside SQLite transaction: remote work isn't local SQL.
        receipt=None
        if fault!='before_effect':receipt=self.provider.deliver(oid,snap)
        status='UNKNOWN' if fault in ('lost_ack','before_effect') else 'SUCCEEDED'
        with self.transaction():
            self.db.execute('UPDATE operations SET status=?,receipt=?,reason=? WHERE id=?',
                (status,json.dumps(receipt) if status=='SUCCEEDED' else None,'ACK_NOT_OBSERVED' if status=='UNKNOWN' else '',oid))
            self._event(oid,auth.user,now,'RESULT_'+status)
        return {'ok':status=='SUCCEEDED','status':status,'simulation':True}
    def reconcile(self,oid,auth,now=1003):
        row=self._owned(oid,auth)
        if row['status']!='UNKNOWN':return {'ok':False,'reason':'NOT_UNKNOWN'}
        receipt=self.provider.lookup(oid)
        if not receipt or receipt['snapshot_hash']!=row['fingerprint']:return {'ok':False,'status':'UNKNOWN','reason':'NO_CONCLUSIVE_RECEIPT'}
        with self.transaction():
            self.db.execute("UPDATE operations SET status='SUCCEEDED',receipt=?,reason='' WHERE id=? AND status='UNKNOWN'",(json.dumps(receipt),oid))
            self._event(oid,auth.user,now,'RECONCILED_FROM_RECEIPT')
        return {'ok':True,'status':'SUCCEEDED','simulation':True}
    def audit(self,oid,auth):
        self._owned(oid,auth)
        return [dict(r) for r in self.db.execute('SELECT * FROM events WHERE operation_id=? ORDER BY seq',(oid,))]

def send_request(runtime=None,auth=None):
    r=runtime or Runtime();a=auth or Auth()
    op=r.prepare('send_report',{'report_id':'R-1','group_id':'finance'},a)
    return r,a,op['operation_id']

def confirm(r,a,oid,now=1001):
    return r.approve(oid,a,now,displayed_fingerprint=r.view(oid,a)['fingerprint'])

def scenario(mode):
    r,a,oid=send_request();steps=[{'label':'候选进入策略关口','data':r.view(oid,a)}]
    if mode=='forged_yes':
        result=r.execute(oid,a);steps.append({'label':'正文的yes没有创建确认记录','data':result})
    elif mode=='reject':
        r.cancel(oid,a,reject=True);result=r.execute(oid,a);steps.append({'label':'拒绝后停止','data':result})
    elif mode=='expired':
        result=confirm(r,a,oid,1060);steps.append({'label':'超时默认拒绝','data':result})
    elif mode=='changed':
        shown=r.view(oid,a);r.groups['finance']['recipients'].append('other@example.invalid')
        result=r.approve(oid,a,1001,shown['fingerprint']);steps.append({'label':'同一组ID，成员变化也要重新确认','data':result})
    elif mode=='revoked':
        confirm(r,a,oid);r.auth_revision=2;result=r.execute(oid,a);steps.append({'label':'领取执行前撤权','data':result})
    else:
        confirm(r,a,oid);steps.append({'label':'可信确认完成，尚未执行','data':r.view(oid,a)})
        result=r.execute(oid,a,fault='lost_ack' if mode in ('unknown','reconcile') else None)
        steps.append({'label':'执行与返回分别观察','data':result})
        if mode=='duplicate':result=r.execute(oid,a);steps.append({'label':'重复点击复用同一结果','data':result})
        if mode=='reconcile':result=r.reconcile(oid,a);steps.append({'label':'按原操作ID查询回执','data':result})
    steps.append({'label':'审计与实际模拟副作用','data':{'status':r.view(oid,a)['status'],'provider_effects':len(r.provider.receipts),'events':r.audit(oid,a)}})
    out={'mode':mode,'steps':steps,'final':steps[-1]['data']};r.close();return out

if __name__=='__main__':
    for mode in ['normal','forged_yes','reject','expired','changed','revoked','duplicate','unknown','reconcile']:
        s=scenario(mode);print(mode,s['final']['status'],s['final']['provider_effects'])
