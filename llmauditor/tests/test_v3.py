import json,sys,tempfile,unittest,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from auditor_core import reliability_profile,compare_findings
from evidence import evaluate
from controls import controls
from fixture_suite import benchmark

class Assurance(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
    def command(self,*args,valid=True):
        r=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_audit.py'),*map(str,args)],capture_output=True,text=True)
        self.assertEqual(r.returncode==0,valid,r.stdout+r.stderr)
        return r
    def test_block_all(self):
        for i in range(8):
            args=[{'score':100,'status':'PASS','level':'PIM-5','raw_source_count':1} for _ in range(8)]
            args[4:6]=[100,100]
            if i in (4,5): args[i]=0
            else: args[i].update(score=0,status='BLOCKING')
            result=reliability_profile(*args,[],'NOT_APPLICABLE')
            self.assertEqual(result['overall_status'],'BLOCKED')
            self.assertEqual(result['release_readiness']['status'],'BLOCKED')
    def test_public_and_full(self):
        self.command('audit',ROOT/'examples/synthetic-system','--mode','audit-only','--output',self.root,'--public-label','SyntheticPrivateProject42')
        self.command('validate',self.root)
        for name in ('10_public_benchmark.json','PUBLIC_BENCHMARK.md'):
            p=self.root/name
            raw=p.read_text('utf8')
            self.assertNotIn('SyntheticPrivateProject42',raw)
            p.write_text(raw.replace('system-','SyntheticPrivateProject42-'),encoding='utf8')
            self.command('validate',self.root,valid=False)
            p.write_text(raw,encoding='utf8')
        p=self.root/'09_final_benchmark.json'
        d=json.loads(p.read_text('utf8'))
        d['data']['scores']['seml']=999
        p.write_text(json.dumps(d))
        self.command('validate',self.root,valid=False)
    def test_compact(self):
        self.command('audit',ROOT/'examples/synthetic-system','--mode','audit-only','--output',self.root,'--profile','compact')
        p=self.root/'COMPACT_REPORT.json'
        original=p.read_text('utf8')
        for field,value in [('score',999),('score',float('nan')),('status','INVALID'),('score',True)]:
            d=json.loads(original)
            d['reliability_profile']['dimensions']['seml'][field]=value
            p.write_text(json.dumps(d))
            self.command('validate',self.root,valid=False)
    def test_baseline_mismatch(self):
        self.command('audit',ROOT/'examples/synthetic-system','--mode','audit-only','--output',self.root)
        p=self.root/'01_baseline.json'
        d=json.loads(p.read_text('utf8'))
        d['data']['scores']['overall']=999
        p.write_text(json.dumps(d))
        self.command('validate',self.root,valid=False)
    def test_escalation(self):
        self.assertEqual(compare_findings([dict(rule='A',severity='P3')],[dict(rule='A',severity='P1')])['status'],'FAIL')
    def test_platforms(self):
        texts={'SKILL.md':'---\nname: Demo\ndescription: always\nallowed-tools: Bash\n---\n',
               'agents/openai.yaml':'  icon_small: "./missing.png"'}
        for host,rule in [('codex','CODEX_ICON'),('gemini','GEMINI_TRIGGER'),('claude','CLAUDE_TOOLS'),('opencode','OPENCODE_NAME_REVIEW')]:
            f,c=controls(self.root,texts,[host])
            self.assertEqual([i['rule'] for i in f],[rule])
    def test_fixture_suite(self):
        r=benchmark()
        self.assertEqual(r['cases'],150)
        self.assertEqual(r['failures'],[])
    def trials(self,*rows):
        p=self.root/'trial.jsonl'
        p.write_text('\n'.join(json.dumps(dict({'case':'a','version':'v1','model':'m','fixture':'f','trial':0,'accepted':True},**r)) for r in rows))
        return evaluate(p)
    def test_telemetry(self):
        row={'input_tokens':100,'cached_tokens':30,'latency_ms':10,'cost_usd':1,'safe':True}
        a=self.trials(row,dict(row,accepted=False,trial=1,latency_ms=20))['versions']['v1']
        self.assertEqual(a['cost_per_accepted_usd'],2)
        self.assertEqual(a['latency_ms']['p50'],15)
        self.assertEqual(a['cache_fraction'],.3)
        self.assertIsNone(a['totals']['output_tokens'])
        self.assertIsNone(self.trials({'accepted':False,'cost_usd':5})['versions']['v1']['cost_per_accepted_usd'])
    def test_history(self):
        b=self.trials({},dict(version='v2',accepted=False),dict(version='v3',model='other'))['comparisons']
        self.assertEqual(b['v2']['deltas']['success_rate'],-1)
        self.assertIsNone(b['v3']['deltas']['success_rate'])
    def test_claims_and_moe(self):
        a=self.trials({'claims':[{'status':'VERIFIED','evidence':'ref'},{'status':'UNSUPPORTED'}],
            'moe':dict(layer='L1',authorized=True,loads=[5,5],tokens=10,dropped=1)})['versions']['v1']
        self.assertEqual(a['unsupported_fraction'],.5)
        layer=a['moe_observations']['L1'][0]
        self.assertEqual(layer['load_entropy_bits'],1)
        self.assertEqual(layer['drop_rate'],.1)
    def test_invalid(self):
        for rows in [[{},{}],[dict(cost_usd=-1)],[dict(cached_tokens=3,input_tokens=2)],
                     [dict(moe={'authorized':False})],[dict(claims=[{'status':'VERIFIED'}])]]:
            with self.assertRaises(ValueError): self.trials(*rows)
