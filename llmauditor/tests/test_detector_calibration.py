"""Matched positive/negative cases for static evidence, without score gaming."""
import json,sys,tempfile,unittest,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import auditor_core as a

class Calibration(unittest.TestCase):
    def analyze(self,files):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);root=Path(td.name)
        for name,text in files.items():
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf-8')
        inv,texts=a.inventory(root)
        return root,inv['files'],texts

    def test_json_syntax_is_not_a_duplicate_directive(self):
        r,files,texts=self.analyze({f'schemas/{i}.json':json.dumps({'required':['name'],'properties':{'name':{'type':'string'}}}) for i in range(4)})
        self.assertEqual(a.factor_audit(files,texts)['findings'],[])
        self.assertEqual(a.prompt_lint(files,texts),[])

    def test_repeated_prose_is_still_detected_as_candidate(self):
        r,files,texts=self.analyze({f'{i}.md':'You must validate the final candidate before delivering production assets.' for i in range(3)})
        findings=a.factor_audit(files,texts)['findings']
        self.assertEqual(len(findings),1)
        self.assertEqual(findings[0]['evidence_level'],'HEURISTIC_CANDIDATE')

    def test_code_format_names_are_not_dependencies(self):
        r,files,texts=self.analyze({'scripts/code.py':"EXTENSIONS={'manifest.yaml','manifest.yml','manifest.json'}\n"})
        self.assertEqual(a.dependency_dag(r,files,texts)['findings'],[])

    def test_optional_contract_is_not_a_required_resource(self):
        r,files,texts=self.analyze({'SKILL.md':'Targets may declare `config/context-routing.json`. Optional `config/dependency-contract.json` classifies resources.'})
        self.assertEqual(a.dependency_dag(r,files,texts)['findings'],[])

    def test_required_read_remains_a_defect(self):
        r,files,texts=self.analyze({'scripts/code.py':"from pathlib import Path\nconfig=json.loads((ROOT/'config'/'missing.json').read_text())\n"})
        found=a.dependency_dag(r,files,texts)['findings']
        self.assertEqual([f['rule'] for f in found],['MISSING_DEPENDENCY'])
        self.assertIn('config/missing.json',found[0]['message'])

    def test_required_link_remains_a_defect(self):
        r,files,texts=self.analyze({'SKILL.md':'Read [requirements](references/absent.md) before production.'})
        self.assertEqual(a.dependency_dag(r,files,texts)['findings'][0]['rule'],'MISSING_DEPENDENCY')

    def test_guarded_optional_config_read_is_not_a_missing_resource(self):
        r,files,texts=self.analyze({'scripts/code.py':"def load(target):\n path=target/'config'/'optional.json'\n if not path.exists():return {}\n return json.loads(path.read_text())\n"})
        self.assertEqual(a.dependency_dag(r,files,texts)['findings'],[])

    def test_parameter_input_is_not_a_packaged_dependency(self):
        r,files,texts=self.analyze({'scripts/code.py':"def validate(out):\n return json.loads((out/'generated.json').read_text())\n"})
        self.assertEqual(a.dependency_dag(r,files,texts)['findings'],[])

    def test_wrong_explicit_path_cannot_match_a_different_directory(self):
        r,files,texts=self.analyze({'SKILL.md':'Read [policy](references/policy.md).','other/policy.md':'Other policy.'})
        self.assertEqual(a.dependency_dag(r,files,texts)['findings'][0]['rule'],'MISSING_DEPENDENCY')

    def test_malformed_contract_shape_does_not_crash(self):
        r,files,texts=self.analyze({'config/dependency-contract.json':'[]'})
        self.assertIn('INVALID_DEPENDENCY_CONTRACT',[f['rule'] for f in a.dependency_dag(r,files,texts)['findings']])

    def test_markdown_backlinks_do_not_form_execution_cycles(self):
        r,files,texts=self.analyze({'a.md':'Read [b](b.md).','b.md':'Read [a](a.md).'})
        dag=a.dependency_dag(r,files,texts);self.assertEqual(dag['cycles'],[]);self.assertEqual(dag['edge_count'],2)

    def test_small_density_note_does_not_raise_a_defect(self):
        r,files,texts=self.analyze({'policy.md':'You must validate. Never fabricate. Always cite evidence.'})
        self.assertNotIn('DIRECTIVE_DENSITY',[f['rule'] for f in a.prompt_lint(files,texts)])

    def test_short_self_contained_skill_needs_no_router(self):
        r,files,texts=self.analyze({'SKILL.md':'Purpose: deliver a source-backed report. Must validate claims.'})
        ce=a.context_efficiency_audit(r,files,texts,[],a.dependency_dag(r,files,texts))
        self.assertNotIn('CONTEXT_ROUTING_MISSING',[f['rule'] for f in ce['findings']])

    def test_lexical_coverage_does_not_claim_runtime_closure(self):
        r,files,texts=self.analyze({'SKILL.md':'Execute, validate, correct, revalidate and deliver a report.'})
        graph=a.state_graph(files,texts);self.assertFalse(graph['runtime_verified'])
        self.assertTrue(all(e['runtime_verified'] is False for e in graph['edges']))
        self.assertFalse(next(n for n in graph['nodes'] if n['id']=='memory')['applicable'])

    def test_invalid_dependency_contract_is_not_silently_accepted(self):
        r,files,texts=self.analyze({'SKILL.md':'Read `needed.json`.','config/dependency-contract.json':'not JSON'})
        self.assertIn('INVALID_DEPENDENCY_CONTRACT',[f['rule'] for f in a.dependency_dag(r,files,texts)['findings']])

    def test_output_inside_target_is_rejected_before_mutation(self):
        r,files,texts=self.analyze({'SKILL.md':'Purpose: deliver a report.'})
        out=r/'output'
        cp=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_audit.py'),str(r),'--mode','audit-only','--output',str(out)],capture_output=True,text=True)
        self.assertNotEqual(cp.returncode,0);self.assertFalse(out.exists())

if __name__=='__main__':unittest.main()
