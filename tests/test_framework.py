import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal
from source_first.evidence import init,store,manifest,safe_raw,decode,load,write,Invalid,sha,now,token,validate,pointer,MISSING,http_capture
from source_first.analysis import profile, key_test, relation_test, path_id
from source_first.gates import gate,approve,assess,packet,is_approved,RUBRICS
from source_first.cli import main

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('demo',ROOT/'examples'/'run_demo.py')
demo=importlib.util.module_from_spec(spec); spec.loader.exec_module(demo)
spec=importlib.util.spec_from_file_location('score',ROOT/'evaluations'/'score.py')
scorer=importlib.util.module_from_spec(spec); spec.loader.exec_module(scorer)

class Temp(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)/'work'
    def tearDown(self): self.tmp.cleanup()
    def simple(self,mode='human-only',maps=None):
        init(self.root); plan={'source':'fixture','boundary':'Local fixture only','review_mode':mode,'resources':[{'id':'r','locator':'fixture','parameters':'none','min_discovery':1,'min_repeat':0,'min_holdout':0,'sampling_notes':'Small synthetic test','map_paths':maps or []}],'coverage_exceptions':[{'check_id':'holdout-present','reason':'Not collected for this unit test','risk':'Cannot approve phase 5'}]}; write(self.root/'plan.json',plan); return plan
    def add(self,body,fmt='json',cohort='discovery',**kw): return store(self.root,'r',body,fmt,cohort,{},'fixture',**kw)

class EvidenceTests(Temp):
    def test_raw_bytes_and_exact_decimals(self):
        self.simple(); b=b'{"a":1.00,"big":12345678901234567890}\n'; r=self.add(b)
        self.assertEqual(safe_raw(self.root,r),b); self.assertEqual(r['sha256'],sha(b)); self.assertEqual(decode(b,'json')['a'].as_tuple(),Decimal('1.00').as_tuple())
        self.assertNotEqual(token(True),token(1)); self.assertNotEqual(token(1),token(Decimal('1.00')))
    def test_duplicate_json_keys_preserved_but_invalid(self):
        self.simple(); r=self.add(b'{"x":1,"x":2}')
        self.assertEqual(r['parse_status'],'invalid'); self.assertEqual(safe_raw(self.root,r),b'{"x":1,"x":2}'); self.assertEqual(gate(self.root,1)['status'],'blocked')
    def test_missing_null_empty_and_array_duplicates(self):
        p=self.simple(); self.add(b'[{"a":null,"t":["x","x"]},{"t":[]},{"a":"","t":[1,true]}]')
        result=profile(self.root,manifest(self.root),p); rows={r['pattern']:r for r in result['paths']}; self.assertEqual(rows['/*/k:a']['missing_from_parent_objects'],1); self.assertEqual(rows['/*/k:a']['null_count'],1); self.assertEqual(rows['/*/k:a']['empty']['string'],1); self.assertEqual(rows['/*/k:t']['arrays_with_duplicates'],1)
    def test_map_keys_and_literal_wildcard_escape(self):
        p=self.simple(maps=['/k:map']); self.add(b'{"map":{"one":{"x":1},"two":{"x":2}},"*":null,"a/b~c":1}')
        pp={r['pattern']:r for r in profile(self.root,manifest(self.root),p)['paths']}; self.assertEqual(pp['/k:map/@/k:x']['occurrences'],2); self.assertIn('/k:*',pp); self.assertIn('/k:a~1b~0c',pp); self.assertEqual(pointer({'a/b~c':1},'/a~1b~0c'),1)
    def test_csv_and_ndjson(self):
        self.simple(); a=self.add(b'id,v\n01,\n','csv'); b=self.add(b'{"id":"1"}\n\n{"id":"2"}\n','ndjson'); self.assertEqual(decode(safe_raw(self.root,a),'csv'),[{'id':'01','v':''}]); self.assertEqual(len(decode(safe_raw(self.root,b),'ndjson')),2); c=self.add(b'x,x\n1,2\n','csv'); self.assertEqual(c['parse_status'],'invalid')
    def test_http_capture_mock_no_redirect(self):
        self.simple()
        class Response:
            code=200; headers={'content-type':'application/json','content-length':'2'}
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,n):return b'[]'
        with patch('source_first.evidence.build_opener') as op:
            op.return_value.open.return_value=Response(); r=http_capture(self.root,'r','https://example.test/data','json','discovery',{},'fixture')
            self.assertEqual(r['http_status'],200); self.assertEqual(r['response_headers']['content-type'],'application/json'); self.assertEqual(r['acquisition_basis'],'http-request'); self.assertEqual(safe_raw(self.root,r),b'[]')
        with self.assertRaises(Invalid): http_capture(self.root,'r','http://example.test','json','discovery',{},'fixture')

class GateTests(Temp):
    def test_hash_tamper_blocks_and_invalidates(self):
        self.simple(); r=self.add(b'[]'); approve(self.root,1,'reviewer','Accept test coverage gap'); self.assertTrue(is_approved(self.root,1)); (self.root/r['file']).write_bytes(b'{}'); self.assertEqual(gate(self.root,1)['status'],'blocked'); self.assertFalse(is_approved(self.root,1))
    def test_orphan_and_unknown_exception_block(self):
        p=self.simple(); self.add(b'[]'); (self.root/'raw'/'orphan.body').write_bytes(b'[]'); self.assertEqual(gate(self.root,1)['status'],'blocked'); (self.root/'raw'/'orphan.body').unlink(); p['coverage_exceptions'].append({'check_id':'integrity','reason':'test','risk':'test'});write(self.root/'plan.json',p); self.assertEqual(gate(self.root,1)['status'],'blocked')
    def test_repeat_import_time_is_not_temporal_evidence(self):
        p=self.simple(); p['resources'][0]['min_repeat']=1; write(self.root/'plan.json',p); self.add(b'[]'); self.add(b'[1]',cohort='repeat'); self.assertEqual(gate(self.root,1)['status'],'blocked')
    def test_upstream_approval_and_profile_tamper(self):
        p=self.simple(); self.add(b'[1]'); self.assertEqual(main(['-w',str(self.root),'profile']),2); approve(self.root,1,'reviewer','Fixture'); write(self.root/'artifacts'/'profile.json',profile(self.root,manifest(self.root),p)); approve(self.root,2,'reviewer','Fixture'); self.assertTrue(is_approved(self.root,2)); x=load(self.root/'artifacts'/'profile.json'); x['paths'][0]['occurrences']=999; write(self.root/'artifacts'/'profile.json',x); self.assertEqual(gate(self.root,2)['status'],'blocked')
    def test_new_capture_invalidates_approval(self):
        self.simple(); self.add(b'[]'); approve(self.root,1,'reviewer','Fixture'); self.add(b'[1]'); self.assertFalse(is_approved(self.root,1))
    def test_llm_review_required_bound_and_fail_closed(self):
        self.simple('llm-assisted'); self.add(b'[]'); self.assertEqual(gate(self.root,1)['status'],'blocked'); p=packet(self.root,1)
        def result(status='pass'):
            return {'phase':1,'subject_sha256':p['subject_sha256'],'rubric_sha256':p['rubric_sha256'],'evaluator':'fixture reviewer','model':'mock-not-real','evaluated_at':now(),'dimensions':[{'id':d,'status':status if i==0 else 'pass','reason':'Mock fixture only','references':[{'artifact':'plan','pointer':'/boundary'}]} for i,d in enumerate(RUBRICS[1])],'limitations':['No model executed.']}
        for status in ('fail','uncertain'):
            write(self.root/'reviews'/'phase-1.json',result(status)); self.assertEqual(gate(self.root,1)['status'],'blocked')
        bad=result(); bad['dimensions'][0]['references']=[{'artifact':'plan','pointer':'/does-not-exist'}]; write(self.root/'reviews'/'phase-1.json',bad); self.assertEqual(gate(self.root,1)['status'],'blocked')
        bad=result();bad['dimensions'][0]['references']=[{'capture_id':'0'*32,'pointer':''}];write(self.root/'reviews'/'phase-1.json',bad);self.assertEqual(gate(self.root,1)['status'],'blocked')
        write(self.root/'reviews'/'phase-1.json',result()); self.assertEqual(gate(self.root,1)['status'],'ready'); approve(self.root,1,'person','Mock fixture'); self.add(b'[1]');self.assertEqual(gate(self.root,1)['status'],'blocked')
    def test_holdout_exclusion_and_all_gates(self):
        p,refs=demo.prepare(self.root); hold=next(r for r in manifest(self.root) if r['cohort']=='holdout'); self.assertEqual(main(['-w',str(self.root),'evidence',hold['id'],'--holdout']),2); demo.prepare_model(self.root,p,refs); self.assertEqual(gate(self.root,5)['status'],'ready');
        with self.assertRaises(Invalid):approve(self.root,5,'synthetic-fixture-author','Self approval')
        demo.synthetic_approve(self.root,5);self.assertTrue(is_approved(self.root,5)); g=gate(self.root,4); self.assertEqual(g['details']['relationship_tests']['reading-station']['left']['matched_records'],6); self.assertEqual(gate(self.root,5)['details']['holdout']['usable_captures'],2)
    def test_novel_holdout_requires_disposition(self):
        p,refs=demo.prepare(self.root,novel_holdout=True); model=demo.prepare_model(self.root,p,refs); g=gate(self.root,5); self.assertEqual(g['status'],'blocked'); issues=g['details']['holdout']['issues']; self.assertTrue(any(k.startswith('new-path:') for k in issues)); model['holdout_dispositions']={k:'Unresolved fixture variant, preserve and review' for k in issues};write(self.root/'artifacts'/'model.json',model);self.assertEqual(gate(self.root,5)['status'],'ready')
    def test_unsupported_key_and_uncovered_path_block(self):
        p,refs=demo.prepare(self.root); demo.prepare_model(self.root,p,refs); ep=self.root/'artifacts'/'entities.json'; e=load(ep); e['entities'][0]['keys'][0]['fields']=['/nonexistent'];write(ep,e); self.assertEqual(gate(self.root,3)['status'],'blocked'); e['entities'][0]['keys'][0]['fields']=['/id'];e['classifications'].pop();write(ep,e);self.assertEqual(gate(self.root,3)['status'],'blocked')
    def test_holdout_evidence_cannot_be_used_in_discovery_catalog(self):
        p,refs=demo.prepare(self.root);demo.prepare_model(self.root,p,refs); ep=self.root/'artifacts'/'entities.json';e=load(ep); h=next(r for r in manifest(self.root) if r['cohort']=='holdout');e['entities'][0]['evidence']=[{'capture_id':h['id'],'pointer':'/0'}];write(ep,e);self.assertEqual(gate(self.root,3)['status'],'blocked')

class EvalTests(unittest.TestCase):
    def test_benchmark_scorer(self):
        cases=load(ROOT/'evaluations'/'fixtures'/'cases.json'); r={'model':'mock','evaluated_at':now(),'results':[{'id':c['id'],'status':c['expected']} for c in cases['cases']]}; self.assertEqual(scorer.score(cases,r)['accuracy'],1);r['results'][0]['status']='pass';self.assertEqual(scorer.score(cases,r)['false_pass_count'],1);r['results'].pop();
        with self.assertRaises(ValueError):scorer.score(cases,r)

if __name__=='__main__':unittest.main()
