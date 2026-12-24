"""python examples/test_context_runtime.py；只用Python3.11标准库。"""
import unittest
from copy import deepcopy
from tempfile import TemporaryDirectory
from pathlib import Path
from context_runtime import *

class ContextTests(unittest.TestCase):
    def setUp(self):self.c=sample_control();self.g=sample_groups();self.b=Budget(window=5500,output_reserve=1000,safety_reserve=500)
    def test_budget_reserves(self):self.assertEqual(Budget().input_limit,9000)
    def test_budget_edges(self):
        b=Budget(window=1000,output_reserve=100,safety_reserve=100)
        self.assertEqual([b.status(n) for n in [519,520,679,680,800,801]],['KEEP','LIGHT','LIGHT','COMPACT','COMPACT','BLOCK'])
    def test_invalid_budget(self):
        for kwargs in [{'window':True},{'window':2000,'output_reserve':1500,'safety_reserve':500},{'light_at':.9,'compact_at':.8}]:
            with self.assertRaises(BoundaryError):Budget(**kwargs)
    def test_measure_whole_request(self):
        base=envelope(self.c,[]);large=envelope(self.c,[],tools=[{'description':'说明'*100}]);self.assertGreater(units(large),units(base))
    def test_bytes_not_characters(self):self.assertGreater(len('草稿'.encode()),len('草稿'))
    def test_good_preserved(self):self.assertTrue(check_candidate(self.c,candidate_for(self.c))['ok'])
    def test_missing_constraint(self):self.assertIn('hard_constraints',check_candidate(self.c,candidate_for(self.c,'missing_constraint'))['failed_fields'])
    def test_changed_goal(self):self.assertIn('goal',check_candidate(self.c,candidate_for(self.c,'changed_goal'))['failed_fields'])
    def test_false_completion(self):self.assertIn('pending_plan',check_candidate(self.c,candidate_for(self.c,'false_completion'))['failed_fields'])
    def test_lost_key(self):self.assertIn('used_idempotency_keys',check_candidate(self.c,candidate_for(self.c,'lost_key'))['failed_fields'])
    def test_invented_version(self):self.assertIn('evidence_refs',check_candidate(self.c,candidate_for(self.c,'invented_ref'))['failed_fields'])
    def test_extra_identity(self):self.assertEqual(check_candidate(self.c,candidate_for(self.c,'extra_identity'))['code'],'INVALID_CANDIDATE_FIELDS')
    def test_bad_narrative(self):
        c=candidate_for(self.c);c['narrative']='';self.assertEqual(check_candidate(self.c,c)['code'],'INVALID_NARRATIVE')
    def test_inputs_not_mutated(self):
        before=deepcopy((self.c,self.g));compact_request(self.c,self.g,candidate_for(self.c),self.b);self.assertEqual((self.c,self.g),before)
    def test_light_removes_debug(self):self.assertNotIn('debug', [g['kind'] for g in light_cleanup(self.g)[0]])
    def test_light_replaces_payload(self):
        clean,_=light_cleanup(self.g);m=next(g for g in clean if g['kind']=='tool')['messages'];self.assertEqual(len(m),2);self.assertIn('artifact:sales-sep-v1',m[1]['content'])
    def test_light_smaller(self):self.assertLess(units(envelope(self.c,light_cleanup(self.g)[0])),units(envelope(self.c,self.g)))
    def test_protocol_pair_valid(self):self.assertTrue(validate_messages(flatten(self.g)))
    def test_protocol_orphan(self):
        with self.assertRaisesRegex(BoundaryError,'ORPHAN_TOOL_RESULT'):validate_messages([flatten(self.g)[-3]])
    def test_protocol_missing(self):
        tool=next(g for g in self.g if g['kind']=='tool')
        with self.assertRaisesRegex(BoundaryError,'MISSING_TOOL_RESULT'):validate_messages(tool['messages'][:1])
    def test_batch_calls_closed(self):
        self.assertTrue(validate_messages([{'role':'assistant','tool_calls':[{'id':'a'},{'id':'b'}]},{'role':'tool','tool_call_id':'b'},{'role':'tool','tool_call_id':'a'}]))
    def test_protocol_duplicate_call(self):
        with self.assertRaisesRegex(BoundaryError,'INVALID_CALL_ID'):validate_messages([{'role':'assistant','tool_calls':[{'id':'a'},{'id':'a'}]}])
    def test_compact_ready(self):
        r=compact_request(self.c,self.g,candidate_for(self.c),self.b);self.assertTrue(r['ok']);self.assertEqual(r['request']['control'],self.c);self.assertLessEqual(r['after_u'],self.b.input_limit)
    def test_rejected_not_callable(self):
        r=compact_request(self.c,self.g,candidate_for(self.c,'missing_constraint'),self.b);self.assertIsNone(r['request']);self.assertIn('DO_NOT_CALL_MODEL',r['trace'])
    def test_minimum_overflow_not_callable(self):
        r=compact_request(self.c,self.g,candidate_for(self.c),Budget(window=1200,output_reserve=300,safety_reserve=300));self.assertEqual(r['code'],'INPUT_STILL_TOO_LARGE');self.assertIsNone(r['request'])
    def test_tools_count_after_compact(self):
        r=compact_request(self.c,self.g,candidate_for(self.c),self.b,tools=[{'name':'huge','schema':'x'*6000}]);self.assertFalse(r['ok']);self.assertIsNone(r['request'])
    def test_policy_keep(self):self.assertEqual(run_policy(self.c,[],Budget())['code'],'KEEP')
    def test_policy_light_enough(self):
        result=run_policy(self.c,self.g,Budget(window=22000,output_reserve=1000,safety_reserve=500))
        self.assertEqual(result['code'],'LIGHT_READY');self.assertEqual(result['attempts'],0)
    def test_policy_one_attempt(self):
        r=run_policy(self.c,self.g,self.b,candidate=candidate_for(self.c,'lost_key'));self.assertFalse(r['ok']);self.assertEqual(r['attempts'],1)
    def test_policy_no_budget(self):self.assertEqual(run_policy(self.c,self.g,self.b,max_compactions=0)['code'],'COMPACTION_BUDGET_EXHAUSTED')
    def test_store_scope(self):
        s=SnapshotStore();scope=('t-a','u-1','thread-1');s.save(scope,self.c,expected_revision=0)
        self.assertIsNone(s.load(('t-b','u-1','thread-1')));self.assertIsNone(s.load(('t-a','u-2','thread-1')));s.close()
    def test_store_ttl_before_purge(self):
        now=[100.];s=SnapshotStore(clock=lambda:now[0]);scope=('t','u','h');s.save(scope,self.c,expected_revision=0,ttl=60);now[0]=160
        self.assertIsNone(s.load(scope));self.assertEqual(s.db.execute('SELECT count(*) FROM snapshot').fetchone()[0],1);self.assertEqual(s.purge_expired(),1);s.close()
    def test_store_cas(self):
        s=SnapshotStore();scope=('t','u','h');s.save(scope,self.c,expected_revision=0);s.save(scope,{'new':True},expected_revision=1)
        with self.assertRaisesRegex(BoundaryError,'REVISION_CONFLICT'):s.save(scope,self.c,expected_revision=1)
        self.assertEqual(s.load(scope)['body'],{'new':True});s.close()
    def test_store_delete_old_writer(self):
        s=SnapshotStore();scope=('t','u','h');s.save(scope,self.c,expected_revision=0);self.assertEqual(s.delete(scope),1)
        with self.assertRaisesRegex(BoundaryError,'REVISION_CONFLICT'):s.save(scope,self.c,expected_revision=1)
        self.assertIsNone(s.load(scope));s.close()
    def test_store_integrity(self):
        s=SnapshotStore();scope=('t','u','h');s.save(scope,self.c,expected_revision=0);s.db.execute("UPDATE snapshot SET body='{}'")
        with self.assertRaisesRegex(BoundaryError,'INTEGRITY_MISMATCH'):s.load(scope)
        s.close()
    def test_snapshot_persistence(self):
        with TemporaryDirectory() as d:
            p=str(Path(d)/'state.db');s=SnapshotStore(p);s.save(('t','u','h'),self.c,expected_revision=0);s.close();s=SnapshotStore(p);self.assertEqual(s.load(('t','u','h'))['body'],self.c);s.close()
    def test_idempotency_same_payload(self):
        s=DraftService();s.create('t','u','k',{'text':'draft'});r=s.create('t','u','k',{'text':'draft'});self.assertTrue(r['replayed']);self.assertEqual(s.executions,1);s.close()
    def test_idempotency_conflict(self):
        s=DraftService();s.create('t','u','k',{'text':'one'})
        with self.assertRaisesRegex(BoundaryError,'IDEMPOTENCY_PAYLOAD_CONFLICT'):s.create('t','u','k',{'text':'two'})
        self.assertEqual(s.executions,1);s.close()
    def test_idempotency_scope(self):
        s=DraftService();s.create('t','u1','k',{});s.create('t','u2','k',{});self.assertEqual(s.executions,2);s.close()
    def test_idempotency_persistence(self):
        with TemporaryDirectory() as d:
            p=str(Path(d)/'draft.db');s=DraftService(p);s.create('t','u','k',{});s.close();s=DraftService(p);self.assertTrue(s.create('t','u','k',{})['replayed']);self.assertEqual(s.executions,0);s.close()

if __name__=='__main__':unittest.main(verbosity=2)
