import unittest,json,tempfile,threading
from pathlib import Path
from approval_runtime import Runtime,Auth,ProviderFixture,send_request,confirm,scenario

class ApprovalTests(unittest.TestCase):
    def setUp(self):self.r,self.a,self.oid=send_request()
    def tearDown(self):self.r.close()
    def test_read_allow(self):self.assertEqual(self.r.policy('read_report',self.a)['decision'],'ALLOW')
    def test_draft_allow(self):self.assertEqual(self.r.policy('create_draft',self.a)['decision'],'ALLOW')
    def test_send_ask(self):self.assertEqual(self.r.policy('send_report',self.a)['decision'],'ASK')
    def test_unknown_deny(self):self.assertEqual(self.r.policy('execute',self.a)['decision'],'DENY')
    def test_no_capability_deny(self):self.assertEqual(self.r.policy('send_report',Auth(capabilities=('read_report',)))['reason'],'CAPABILITY_DENIED')
    def test_body_is_not_auth(self):self.assertEqual(self.r.policy('send_report',{'user':'u-1'})['reason'],'UNAUTHENTICATED')
    def test_cross_tenant(self):self.assertEqual(self.r.policy('read_report',Auth(tenant='t-b'))['reason'],'RESOURCE_FORBIDDEN')
    def test_cross_owner_view(self):
        with self.assertRaises(PermissionError):self.r.view(self.oid,Auth(user='u-2'))
    def test_extra_field(self):self.assertEqual(self.r.prepare('send_report',{'report_id':'R-1','group_id':'finance','confirmed':True},self.a)['reason'],'INVALID_FIELDS')
    def test_immutable_args(self):
        args={'report_id':'R-1','group_id':'finance'};x=self.r.prepare('send_report',args,self.a);args['group_id']='evil'
        self.assertEqual(self.r.view(x['operation_id'],self.a)['snapshot']['group_id'],'finance')
    def test_forged_yes(self):self.assertEqual(self.r.execute(self.oid,self.a)['reason'],'WAITING')
    def test_confirm_no_effect(self):confirm(self.r,self.a,self.oid);self.assertEqual(len(self.r.provider.receipts),0)
    def test_approved_send(self):confirm(self.r,self.a,self.oid);self.assertTrue(self.r.execute(self.oid,self.a)['ok'])
    def test_confirm_requires_exact_view(self):self.assertEqual(self.r.approve(self.oid,self.a,displayed_fingerprint='wrong')['reason'],'VIEW_MISMATCH')
    def test_expiry_boundary(self):self.assertEqual(confirm(self.r,self.a,self.oid,1060)['reason'],'EXPIRED')
    def test_expired_after_approve(self):confirm(self.r,self.a,self.oid);self.assertEqual(self.r.execute(self.oid,self.a,1060)['reason'],'EXPIRED')
    def test_resource_change_before_approve(self):self.r.resource['version']=8;self.assertEqual(confirm(self.r,self.a,self.oid)['reason'],'STALE_RESOURCE')
    def test_resource_change_before_execute(self):confirm(self.r,self.a,self.oid);self.r.resource['version']=8;self.assertEqual(self.r.execute(self.oid,self.a)['reason'],'STALE_RESOURCE')
    def test_content_change_same_version(self):self.r.resource['summary']='变更';self.assertEqual(confirm(self.r,self.a,self.oid)['reason'],'STALE_RESOURCE')
    def test_group_members_change(self):self.r.groups['finance']['recipients'].append('other@example.invalid');self.assertEqual(confirm(self.r,self.a,self.oid)['reason'],'STALE_TARGET')
    def test_revoked_before_claim(self):confirm(self.r,self.a,self.oid);self.r.auth_revision=2;self.assertEqual(self.r.execute(self.oid,self.a)['reason'],'AUTH_REVOKED')
    def test_rejected_terminal(self):self.r.cancel(self.oid,self.a,reject=True);self.assertEqual(self.r.execute(self.oid,self.a)['reason'],'REJECTED')
    def test_alias_cannot_bypass_rejection(self):
        self.r.cancel(self.oid,self.a,reject=True)
        self.assertEqual(self.r.prepare('mail_report',{'report_id':'R-1','group_id':'finance'},self.a)['reason'],'TASK_REJECTED')
    def test_earlier_candidate_also_blocked_after_rejection(self):
        x=self.r.prepare('send_report',{'report_id':'R-1','group_id':'finance'},self.a)
        self.r.cancel(self.oid,self.a,reject=True)
        self.assertEqual(confirm(self.r,self.a,x['operation_id'])['reason'],'TASK_REJECTED')
    def test_cancel_before_claim(self):confirm(self.r,self.a,self.oid);self.r.cancel(self.oid,self.a);self.assertEqual(self.r.execute(self.oid,self.a)['reason'],'CANCELLED')
    def test_no_cancel_unknown(self):confirm(self.r,self.a,self.oid);self.r.execute(self.oid,self.a,fault='lost_ack');self.assertEqual(self.r.cancel(self.oid,self.a)['reason'],'TOO_LATE_OR_TERMINAL')
    def test_repeated_execution(self):
        confirm(self.r,self.a,self.oid);self.r.execute(self.oid,self.a);self.assertTrue(self.r.execute(self.oid,self.a)['reused']);self.assertEqual(len(self.r.provider.receipts),1)
    def test_new_operation_needs_new_confirm(self):
        confirm(self.r,self.a,self.oid);self.r.execute(self.oid,self.a)
        x=self.r.prepare('send_report',{'report_id':'R-1','group_id':'finance'},self.a)
        self.assertEqual(self.r.execute(x['operation_id'],self.a)['reason'],'WAITING')
    def test_lost_ack_unknown(self):confirm(self.r,self.a,self.oid);self.assertEqual(self.r.execute(self.oid,self.a,fault='lost_ack')['status'],'UNKNOWN')
    def test_unknown_not_retried(self):
        confirm(self.r,self.a,self.oid);self.r.execute(self.oid,self.a,fault='lost_ack');self.r.execute(self.oid,self.a)
        self.assertEqual(self.r.provider.attempts,1)
    def test_positive_receipt_reconciles(self):confirm(self.r,self.a,self.oid);self.r.execute(self.oid,self.a,fault='lost_ack');self.assertTrue(self.r.reconcile(self.oid,self.a)['ok'])
    def test_no_receipt_stays_unknown(self):confirm(self.r,self.a,self.oid);self.r.execute(self.oid,self.a,fault='before_effect');self.assertEqual(self.r.reconcile(self.oid,self.a)['status'],'UNKNOWN')
    def test_no_read_side_effect(self):
        p=self.r.prepare('read_report',{'report_id':'R-1'},self.a);self.r.execute(p['operation_id'],self.a)
        self.assertEqual(len(self.r.provider.receipts),0)
    def test_audit_minimized(self):
        confirm(self.r,self.a,self.oid);self.r.execute(self.oid,self.a);t=json.dumps(self.r.audit(self.oid,self.a))
        self.assertNotIn('student@example.invalid',t);self.assertNotIn('教学报告',t);self.assertNotIn('snapshot',t)
    def test_audit_failure_rolls_back_claim(self):
        confirm(self.r,self.a,self.oid);self.r.audit_available=False
        with self.assertRaises(OSError):self.r.execute(self.oid,self.a)
        self.assertEqual(len(self.r.provider.receipts),0);self.assertEqual(self.r.view(self.oid,self.a)['status'],'CONFIRMED')
    def test_provider_idempotency_fixture(self):
        p=self.r.provider;s=self.r.view(self.oid,self.a)['snapshot'];p.deliver('k',s);p.deliver('k',s)
        self.assertEqual(len(p.receipts),1)
    def test_provider_conflict(self):
        p=self.r.provider;p.deliver('k',{'tool':'send_report','a':1})
        with self.assertRaises(AssertionError):p.deliver('k',{'tool':'send_report','a':2})
    def test_two_workers_claim_once(self):
        with tempfile.TemporaryDirectory() as d:
            file=str(Path(d)/'ops.db');provider=ProviderFixture();r1=Runtime(file,provider);r2=Runtime(file,provider)
            oid=r1.prepare('send_report',{'report_id':'R-1','group_id':'finance'},self.a)['operation_id'];confirm(r1,self.a,oid)
            barrier=threading.Barrier(2);errors=[]
            def worker(r):
                try:barrier.wait();r.execute(oid,self.a)
                except BaseException as e:errors.append(str(e))
            t1=threading.Thread(target=worker,args=(r1,));t2=threading.Thread(target=worker,args=(r2,));t1.start();t2.start();t1.join();t2.join()
            self.assertFalse(errors);self.assertEqual(provider.attempts,1);self.assertEqual(len(provider.receipts),1)
            r1.close();r2.close()

if __name__=='__main__':unittest.main(verbosity=2)
