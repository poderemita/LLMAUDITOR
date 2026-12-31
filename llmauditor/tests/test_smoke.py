import json, subprocess, sys, tempfile, unittest, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/'examples'/'synthetic-system'
NAMES=['00_inventory','01_baseline','02_seml_audit','03_seml_remediation','04_seml_validation','05_msh_audit','06_msh_remediation','07_msh_validation','08_regression','09_final_benchmark','10_public_benchmark']

class Smoke(unittest.TestCase):
    def run_mode(self, mode, td, post=None):
        cmd=[sys.executable,str(ROOT/'scripts'/'run_audit.py'),str(TARGET),'--mode',mode,'--output',td,'--public-label','synthetic-system']
        if post: cmd += ['--post-target',str(post)]
        return subprocess.run(cmd,capture_output=True,text=True)

    def assert_common(self, td, mode):
        for name in NAMES:
            p=Path(td)/f'{name}.json'
            self.assertTrue(p.exists(),name)
            obj=json.loads(p.read_text(encoding='utf-8'))
            self.assertEqual(obj['execution_mode'],mode)
        self.assertTrue((Path(td)/'PRIVATE_REPORT.md').exists())
        self.assertTrue((Path(td)/'PUBLIC_BENCHMARK.md').exists())
        pub=json.loads((Path(td)/'10_public_benchmark.json').read_text(encoding='utf-8'))['data']
        blob=json.dumps(pub).lower()
        self.assertNotIn('worker.md',blob)
        self.assertNotIn('excerpt',blob)
        self.assertEqual(pub['execution_mode'],mode)

    def test_mode_is_required(self):
        with tempfile.TemporaryDirectory() as td:
            p=subprocess.run([sys.executable,str(ROOT/'scripts'/'run_audit.py'),str(TARGET),'--output',td],capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0)
            self.assertIn('--mode',p.stderr)

    def test_audit_only(self):
        with tempfile.TemporaryDirectory() as td:
            p=self.run_mode('audit-only',td)
            self.assertEqual(p.returncode,0,p.stderr+p.stdout)
            self.assert_common(td,'audit-only')
            seml=json.loads((Path(td)/'03_seml_remediation.json').read_text(encoding='utf-8'))['data']
            msh=json.loads((Path(td)/'06_msh_remediation.json').read_text(encoding='utf-8'))['data']
            reg=json.loads((Path(td)/'08_regression.json').read_text(encoding='utf-8'))['data']
            self.assertEqual(seml['status'],'SKIPPED_BY_MODE'); self.assertEqual(seml['items'],[])
            self.assertEqual(msh['status'],'SKIPPED_BY_MODE'); self.assertEqual(msh['items'],[])
            self.assertEqual(reg['status'],'NOT_APPLICABLE')

    def test_audit_and_propose(self):
        with tempfile.TemporaryDirectory() as td:
            p=self.run_mode('audit-and-propose',td)
            self.assertEqual(p.returncode,0,p.stderr+p.stdout)
            self.assert_common(td,'audit-and-propose')
            seml=json.loads((Path(td)/'03_seml_remediation.json').read_text(encoding='utf-8'))['data']
            msh=json.loads((Path(td)/'06_msh_remediation.json').read_text(encoding='utf-8'))['data']
            self.assertEqual(seml['status'],'PROPOSED'); self.assertFalse(seml['mutation_permitted'])
            self.assertEqual(msh['status'],'PROPOSED'); self.assertFalse(msh['mutation_permitted'])
            for item in seml['items']+msh['items']:
                self.assertEqual(item['execution_status'],'NOT_EXECUTED')

    def test_post_target_rejected_outside_remediate(self):
        with tempfile.TemporaryDirectory() as td:
            p=self.run_mode('audit-and-propose',td,post=TARGET)
            self.assertNotEqual(p.returncode,0)
            self.assertIn('--post-target is only valid',p.stderr)

    def test_audit_and_remediate_contract(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as post_td:
            post=Path(post_td)/'post'; shutil.copytree(TARGET,post)
            p=self.run_mode('audit-and-remediate',td,post=post)
            self.assertEqual(p.returncode,0,p.stderr+p.stdout)
            self.assert_common(td,'audit-and-remediate')
            seml=json.loads((Path(td)/'03_seml_remediation.json').read_text(encoding='utf-8'))['data']
            msh=json.loads((Path(td)/'06_msh_remediation.json').read_text(encoding='utf-8'))['data']
            reg=json.loads((Path(td)/'08_regression.json').read_text(encoding='utf-8'))['data']
            final=json.loads((Path(td)/'09_final_benchmark.json').read_text(encoding='utf-8'))['data']
            self.assertEqual(seml['status'],'POST_TARGET_SUPPLIED'); self.assertTrue(seml['mutation_permitted'])
            self.assertEqual(msh['status'],'POST_TARGET_SUPPLIED'); self.assertTrue(msh['mutation_permitted'])
            self.assertEqual(reg['status'],'PASS')
            self.assertTrue(final['execution']['both_audit_phases_completed_before_remediation'])
            self.assertFalse(final['execution']['static_engine_mutated_target'])

    def test_validator_all_modes(self):
        for mode in ['audit-only','audit-and-propose','audit-and-remediate']:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as td:
                p=self.run_mode(mode,td)
                self.assertEqual(p.returncode,0,p.stderr+p.stdout)
                val=subprocess.run([sys.executable,str(ROOT/'scripts'/'validate_artifacts.py'),td],capture_output=True,text=True)
                self.assertEqual(val.returncode,0,val.stderr+val.stdout)
                self.assertIn('PASS',val.stdout)


    def test_reliability_profile_present(self):
        with tempfile.TemporaryDirectory() as td:
            p=self.run_mode('audit-only',td)
            self.assertEqual(p.returncode,0,p.stderr+p.stdout)
            final=json.loads((Path(td)/'09_final_benchmark.json').read_text(encoding='utf-8'))['data']
            profile=final['reliability_profile']
            expected={'project_intent_maturity','context_efficiency','authority_quality','structural_reliability','seml','msh','testability','delivery_integrity'}
            self.assertEqual(set(profile['dimensions']),expected)
            self.assertTrue(profile['non_compensatory'])
            self.assertIn(profile['overall_status'],{'PASS','CONDITIONAL','BLOCKED'})
            self.assertFalse(final['reliability_preflight']['authority_quality']['volume_affects_score'])

    def test_pim_discovery_questions_for_vague_system(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as target_td, TemporaryDirectory() as out_td:
            Path(target_td,'note.md').write_text('A small experimental prompt.',encoding='utf-8')
            cmd=[sys.executable,str(ROOT/'scripts'/'run_audit.py'),target_td,'--mode','audit-only','--output',out_td]
            p=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr+p.stdout)
            baseline=json.loads((Path(out_td)/'01_baseline.json').read_text(encoding='utf-8'))['data']
            pim=baseline['reliability_preflight']['project_intent_maturity']
            self.assertEqual(pim['status'],'BLOCKING')
            self.assertGreater(len(pim['discovery_questions']),0)

    def test_public_report_keeps_source_volume_separate(self):
        with tempfile.TemporaryDirectory() as td:
            p=self.run_mode('audit-only',td)
            self.assertEqual(p.returncode,0,p.stderr+p.stdout)
            pub=json.loads((Path(td)/'10_public_benchmark.json').read_text(encoding='utf-8'))['data']
            self.assertFalse(pub['authority']['source_volume_is_quality_score'])
            self.assertIn('raw_source_count_bucket',pub['authority'])


    def test_dependency_contract_classifies_nonpackaged_refs(self):
        with tempfile.TemporaryDirectory() as target_td, tempfile.TemporaryDirectory() as out_td:
            t=Path(target_td); (t/'config').mkdir()
            (t/'SKILL.md').write_text('Purpose: build output.json. Must validate delivery.',encoding='utf-8')
            (t/'config'/'dependency-contract.json').write_text(json.dumps({
                'runtime_generated':['output.json'],
                'external':[], 'informational':[], 'optional':[],
                'informational_source_patterns':[], 'ignore_edges':[]
            }),encoding='utf-8')
            cmd=[sys.executable,str(ROOT/'scripts'/'run_audit.py'),target_td,'--mode','audit-only','--output',out_td]
            p=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr+p.stdout)
            msh=json.loads((Path(out_td)/'05_msh_audit.json').read_text(encoding='utf-8'))['data']
            missing=[f for f in msh['dependency_dag']['findings'] if f['rule']=='MISSING_DEPENDENCY']
            self.assertEqual(missing,[])


    def test_context_routing_excludes_historical_repetition(self):
        with tempfile.TemporaryDirectory() as target_td, tempfile.TemporaryDirectory() as out_td:
            t=Path(target_td); (t/'config').mkdir(); (t/'memory').mkdir()
            (t/'SKILL.md').write_text('Purpose: deliver a validated report. Must validate. Source precedence applies.',encoding='utf-8')
            repeated=('This historical record is intentionally repetitive and should be loaded on demand only.\n'*80)
            (t/'memory'/'history.md').write_text(repeated,encoding='utf-8')
            (t/'config'/'context-routing.json').write_text(json.dumps({'always_active':['SKILL.md'],'on_demand':[],'historical':['memory/**'],'excluded':[]}),encoding='utf-8')
            cmd=[sys.executable,str(ROOT/'scripts'/'run_audit.py'),target_td,'--mode','audit-only','--output',out_td]
            p=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr+p.stdout)
            base=json.loads((Path(out_td)/'01_baseline.json').read_text(encoding='utf-8'))['data']
            ce=base['reliability_preflight']['context_efficiency']
            self.assertTrue(ce['routing_contract_present'])
            self.assertLess(ce['redundancy_ratio'],0.2)

if __name__=='__main__': unittest.main()
