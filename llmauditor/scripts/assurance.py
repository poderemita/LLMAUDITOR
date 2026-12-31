"""Independent report consistency checks. Static results cannot approve a release."""
import math
from auditor_core import DEFAULTS, reliability_profile, severity_counts, gate, _dimension_status

def decision(scores, findings, regression, profile):
    result = gate(scores['overall'], scores['seml'], scores['msh'], findings, regression)
    if profile['overall_status']=='BLOCKED':
        result['status']='FAIL'
        result['reasons'].append('Blocking reliability profile')
    elif result['status']=='PASS':
        result['status']='CONDITIONAL'
    result['reasons'].append('Static only: independent runtime and platform review required')
    return result

def verify(report):
    scores=report['scores']
    profile=report['reliability_profile']
    dims=profile['dimensions']
    raw={**report['reliability_preflight'], **report['reliability_postflight']}
    findings=report['findings']
    reg=report.get('regression',{}).get('status','NOT_APPLICABLE')
    def require(ok, message):
        if not ok:
            raise ValueError(message)
    def score(x):
        require(type(x) in (float,int) and 0<=x<=100 and math.isfinite(x),'invalid score')
    for item in dims.values():
        score(item['score'])
    for k,item in raw.items():
        score(item['score'])
        require(item['status'] in {_dimension_status(item['score'],k),'BLOCKING'},'invalid dimension status')
    for k in ('overall','legacy_overall','seml','msh'):
        score(scores[k])
    domains=scores['msh_domains']
    for x in domains.values():
        score(x)
    def weighted(values,weights):
        return round(sum(values[k]*v for k,v in weights.items()),1)
    require(set(domains)==set(DEFAULTS['msh_domains']) and weighted(domains,DEFAULTS['msh_domains'])==scores['msh'],'MSH mismatch')
    require(scores['overall']==scores['legacy_overall']==weighted(scores,DEFAULTS['weights']),'aggregate mismatch')
    require(all(f['severity'] in ('P0','P1','P2','P3') for f in findings),'invalid severity')
    require(severity_counts(findings)==report['severity_counts'],'severity mismatch')
    expected=reliability_profile(raw['project_intent_maturity'],raw['context_efficiency'],raw['authority_quality'],
        raw['structural_reliability'],scores['seml'],scores['msh'],raw['testability'],raw['delivery_integrity'],findings,reg)
    require(expected==profile,'inconsistent reliability profile')
    require(decision(scores,findings,reg,profile)==report['release_gate'],'inconsistent release gate')
    require(reg in ('PASS','FAIL','PENDING','NOT_APPLICABLE'),'invalid regression status')
    require(set(report['audit_context']['checks'])==set(report['audit_context']['standards']),'platform coverage mismatch')
    require(report['audit_context']['platform_review']=='PENDING_SEMANTIC_REVIEW','invalid platform claim')
    require(report['runtime_status']=='NOT_EVALUATED','invalid runtime claim')
