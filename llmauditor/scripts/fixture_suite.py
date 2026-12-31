"""Versioned, deterministic detector fixtures. No model or network calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import json
from controls import controls
from auditor_core import inventory, dependency_dag

ROOT=Path(__file__).resolve().parents[1]
def benchmark():
    cases=json.loads((ROOT/'tests/cases.json').read_text(encoding='utf8'))
    counts=Counter()
    failures=[]
    coverage=Counter()
    for case in cases:
        with TemporaryDirectory() as td:
            root=Path(td).resolve()
            for path,text in case['files'].items():
                dest=(root/path).resolve()
                if not dest.is_relative_to(root): raise ValueError('Invalid fixture path')
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_text(text,encoding='utf8')
            inv,texts=inventory(root)
            signals,_=controls(root,texts,[case['host']])
            signals+=dependency_dag(root,inv['files'],texts)['findings']
            seen={f['rule'] for f in signals}
            expected=set(case['expected'])
            coverage[case['category']]+=1
            counts['tp']+=len(expected&seen)
            counts['fp']+=len(seen-expected)
            counts['fn']+=len(expected-seen)
            if seen!=expected:
                failures.append({'case':case['id'],'missing':sorted(expected-seen),'unexpected':sorted(seen-expected)})
    def fraction(k):
        return counts['tp']/(counts['tp']+counts[k]) if counts['tp']+counts[k] else None
    return {'suite':'static-fixtures-v1','cases':len(cases),'exact_matches':len(cases)-len(failures),
            'categories':dict(coverage),'precision':fraction('fp'),'recall':fraction('fn'),'failures':failures}
