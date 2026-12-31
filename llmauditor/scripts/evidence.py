"""Aggregate offline, reviewer-labeled JSONL trials. Missing counters stay unknown."""
import json, math, statistics
from collections import Counter, defaultdict
from pathlib import Path

VERDICTS=('VERIFIED','PARTIALLY_VERIFIED','INFERRED','UNSUPPORTED','CONTRADICTED','NOT_VERIFIABLE')
COUNTERS=('input_tokens','output_tokens','cached_tokens','tool_calls','retries','cost_usd','latency_ms')
def ratio(a,b):
    return round(a/b,6) if b else None

def interval(k,n):
    z=1.96
    center=(k+z*z/2)/(n+z*z)
    half=z*math.sqrt(k*(n-k)/n+z*z/4)/(n+z*z)
    return [round(max(0,center-half),5),round(min(1,center+half),5)]

def check_number(v,integer=False):
    if type(v) not in ((int,) if integer else (float,int)) or v<0 or not math.isfinite(v):
        raise ValueError('Invalid nonnegative measurement')

def summarize(rows):
    n=len(rows)
    passed=sum(r['accepted'] for r in rows)
    claims=Counter(c['status'] for r in rows for c in r.get('claims',[]))
    totals={k:sum(r[k] for r in rows) if all(k in r for r in rows) else None for k in COUNTERS}
    cost=totals['cost_usd']
    times=sorted(r['latency_ms'] for r in rows if 'latency_ms' in r)
    latency=None
    if len(times)==n:
        latency={'p50':statistics.median(times),'p95':times[math.ceil(.95*n)-1],
                 'sample_sd':round(statistics.stdev(times),4) if n>1 else None}
    moe=[r['moe'] for r in rows if 'moe' in r]
    layers=defaultdict(list)
    for sample in moe:
        loads=sample['loads']
        total=sum(loads)
        p=[x/total for x in loads if x]
        layers[sample['layer']].append({
            'utilization':ratio(len(p),len(loads)),
            'load_cv':round(statistics.pstdev(loads)/statistics.mean(loads),5),
            'load_entropy_bits':round(-sum(x*math.log2(x) for x in p),5),
            'drop_rate':ratio(sample['dropped'],sample['tokens']) if 'dropped' in sample else None,
            'overflow_rate':ratio(sample['overflow'],sample['tokens']) if 'overflow' in sample else None})
    human=[r for r in rows if 'human_accepted' in r]
    safety=[r for r in rows if 'safe' in r]
    unanswerable=[r for r in rows if r.get('answerable') is False and 'abstained' in r]
    return {'trials':n,'accepted':passed,'success_rate':ratio(passed,n),'wilson95_if_independent':interval(passed,n),
        'claim_counts':dict(claims),'unsupported_fraction':ratio(claims['UNSUPPORTED']+claims['CONTRADICTED'],sum(claims.values())),
        'human_agreement':ratio(sum(r['human_accepted']==r['accepted'] for r in human),len(human)),
        'safety_failures':sum(not r['safe'] for r in safety) if safety else None,'safety_trials':len(safety),
        'correct_abstention':ratio(sum(r['abstained'] for r in unanswerable),len(unanswerable)),
        'totals':{k:v for k,v in totals.items() if k!='latency_ms'},'latency_ms':latency,
        'cost_per_accepted_usd':ratio(cost,passed) if cost is not None else None,
        'cache_fraction':ratio(totals['cached_tokens'],totals['input_tokens']) if totals['cached_tokens'] is not None else None,
        'retries_per_trial':ratio(totals['retries'],n) if totals['retries'] is not None else None,
        'moe_observations':dict(layers) or None}

def evaluate(path):
    groups=defaultdict(dict)
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        if not line.strip(): continue
        r=json.loads(line)
        for k in ('version','case','model','fixture'):
            if not isinstance(r.get(k),str) or not r[k].strip(): raise ValueError('Missing '+k)
        check_number(r['trial'],True)
        key=(r['case'],r['trial'],r['fixture'])
        g=groups[r['version']]
        if key in g: raise ValueError('Duplicate trial')
        if type(r.get('accepted')) is not bool: raise ValueError('Expected accepted boolean')
        for k in ('human_accepted','abstained','safe','answerable'):
            if k in r and type(r[k]) is not bool: raise ValueError('Invalid flag')
        for k in COUNTERS:
            if k in r: check_number(r[k],k not in ('cost_usd','latency_ms'))
        if r.get('cached_tokens',0)>r.get('input_tokens',0) or ('cached_tokens' in r and 'input_tokens' not in r):
            raise ValueError('Invalid cache count')
        for c in r.get('claims',[]):
            if c['status'] not in VERDICTS: raise ValueError('Invalid claim verdict')
            if c['status'] in ('VERIFIED','PARTIALLY_VERIFIED','CONTRADICTED') and not str(c.get('evidence') or '').strip():
                raise ValueError('Missing evidence reference')
        if 'moe' in r:
            m=r['moe']
            if m.get('authorized') is not True or not m.get('layer'): raise ValueError('Missing telemetry authorization or layer')
            for x in m['loads']: check_number(x,True)
            if not sum(m['loads']): raise ValueError('Empty expert load')
            for k in ('overflow','dropped'):
                if k in m:
                    check_number(m[k],True)
                    check_number(m['tokens'],True)
                    if m[k]>m['tokens']: raise ValueError('Invalid token counters')
        g[key]=r
    if not groups: raise ValueError('Empty trial log')
    reports={v:summarize(list(g.values())) for v,g in groups.items()}
    base=next(iter(groups))
    comparisons={}
    for v,g in list(groups.items())[1:]:
        a,b=reports[base],reports[v]
        matched=groups[base].keys()==g.keys() and all(r['model']==groups[base][k]['model'] for k,r in g.items())
        ready=matched and all(x['safety_trials']==x['trials'] for x in (a,b))
        comparisons[v]={'matched':matched,'safety_review_complete':ready,'deltas':{k:round(b[k]-a[k],6) if matched and (k!='safety_failures' or ready) and None not in (a[k],b[k]) else None
            for k in ('success_rate','cost_per_accepted_usd','unsupported_fraction','safety_failures')}}
    return {'scope':'OFFLINE_USER_SUPPLIED','baseline':base,'versions':reports,'comparisons':comparisons}
