from assurance import verify
from auditor_core import public_sanitize, public_markdown
import argparse,json
from pathlib import Path
from auditor_core import validate_public_payload, EXECUTION_MODES

ORDER=['00_inventory','01_baseline','02_seml_audit','03_seml_remediation','04_seml_validation','05_msh_audit','06_msh_remediation','07_msh_validation','08_regression','09_final_benchmark','10_public_benchmark']
ap=argparse.ArgumentParser(); ap.add_argument('output'); args=ap.parse_args(); out=Path(args.output)
errors=[]; modes=[]
compact=out/'COMPACT_REPORT.json'
if compact.exists():
    if sorted(p.name for p in out.iterdir())!=['COMPACT_REPORT.json']:
        errors.append('compact profile must contain only COMPACT_REPORT.json')
    try:
        report=json.loads(compact.read_text(encoding='utf-8'))
        verify(report)
        required={'schema_version','report_profile','execution_mode','target_fingerprint','scores','reliability_profile','reliability_preflight','reliability_postflight','severity_counts','finding_count','findings','release_gate','inventory','analysis_phases'}
        missing=required-set(report)
        if missing: errors.append('compact report missing '+', '.join(sorted(missing)))
        if report.get('schema_version')!=1 or report.get('report_profile')!='compact': errors.append('invalid compact report schema/profile')
        if report.get('execution_mode')!='audit-only': errors.append('compact profile is allowed only for audit-only')
        dims=report.get('reliability_profile',{}).get('dimensions',{})
        expected={'project_intent_maturity','context_efficiency','authority_quality','structural_reliability','seml','msh','testability','delivery_integrity'}
        if set(dims)!=expected: errors.append('compact report reliability profile is incomplete')
        phases=report.get('analysis_phases',{})
        if not all(phases.get(k) is True for k in ('reliability_preflight','seml','msh','testability','delivery_integrity')): errors.append('compact report did not complete all analysis phases')
        if phases.get('target_mutated') is not False: errors.append('compact audit-only must not mutate the target')
        if report.get('finding_count')!=len(report.get('findings',[])): errors.append('compact report finding_count mismatch')
    except Exception as e: errors.append(f'COMPACT_REPORT.json: invalid json/report: {e}')
    if errors:
        print('\n'.join(errors)); raise SystemExit(1)
    print('PASS: compact audit report validated; all eight dimensions present; audit-only; no target mutation.')
    raise SystemExit(0)
for name in ORDER:
    p=out/f'{name}.json'
    if not p.exists(): errors.append(f'missing {p.name}'); continue
    try: obj=json.loads(p.read_text(encoding='utf-8'))
    except Exception as e: errors.append(f'{p.name}: invalid json: {e}'); continue
    for k in ['artifact_type','schema_version','execution_mode','generated_at','data']:
        if k not in obj: errors.append(f'{p.name}: missing {k}')
    if obj.get('schema_version')!='1.2': errors.append('invalid schema version')
    if obj.get('artifact_type')!=name: errors.append(f'{p.name}: artifact_type mismatch')
    mode=obj.get('execution_mode')
    if mode not in EXECUTION_MODES: errors.append(f'{p.name}: invalid execution_mode {mode!r}')
    elif mode: modes.append(mode)
if modes and len(set(modes))!=1: errors.append('execution_mode mismatch across artifacts')

pub=out/'10_public_benchmark.json'
if pub.exists():
    data=json.loads(pub.read_text(encoding='utf-8')).get('data',{})
    for v in validate_public_payload(data): errors.append('public payload violation: '+v)
    if modes and data.get('execution_mode')!=modes[0]: errors.append('public payload execution_mode mismatch')

for md in ['PRIVATE_REPORT.md','PUBLIC_BENCHMARK.md']:
    if not (out/md).exists(): errors.append('missing '+md)

# Mode-specific contract checks
if modes:
    mode=modes[0]
    def data(name): return json.loads((out/f'{name}.json').read_text(encoding='utf-8'))['data']
    srem=data('03_seml_remediation'); mrem=data('06_msh_remediation'); reg=data('08_regression')
    if mode=='audit-only':
        if srem.get('status')!='SKIPPED_BY_MODE' or mrem.get('status')!='SKIPPED_BY_MODE': errors.append('audit-only remediation must be SKIPPED_BY_MODE')
        if srem.get('items') or mrem.get('items'): errors.append('audit-only must not contain executable remediation items')
        if reg.get('status')!='NOT_APPLICABLE': errors.append('audit-only regression must be NOT_APPLICABLE')
    elif mode=='audit-and-propose':
        if srem.get('status')!='PROPOSED' or mrem.get('status')!='PROPOSED': errors.append('audit-and-propose remediation must be PROPOSED')
        if srem.get('mutation_permitted') or mrem.get('mutation_permitted'): errors.append('audit-and-propose mutation must be false')
        if reg.get('status')!='PENDING': errors.append('audit-and-propose regression must be PENDING')
    elif mode=='audit-and-remediate':
        if not srem.get('mutation_permitted') or not mrem.get('mutation_permitted'): errors.append('audit-and-remediate must permit host mutation')
        if srem.get('status') not in {'READY_FOR_EXECUTION','POST_TARGET_SUPPLIED'}: errors.append('invalid SEML remediation state')
        if mrem.get('status') not in {'READY_FOR_EXECUTION','POST_TARGET_SUPPLIED'}: errors.append('invalid MSH remediation state')

if errors:
    print('\n'.join(errors)); raise SystemExit(1)
finalp=out/'09_final_benchmark.json'
if finalp.exists():
    fd=json.loads(finalp.read_text(encoding='utf-8')).get('data',{})
    try:
        verify(fd)
        if fd['regression']!=data('08_regression'): errors.append('regression mismatch')
        if fd['execution']['mode']!=mode: errors.append('execution mismatch')
        baseline=data('01_baseline')
        if baseline['baseline_integrity']['target_fingerprint']!=data('00_inventory')['target_fingerprint']:
            errors.append('baseline fingerprint mismatch')
        for key,stage in [('seml','02_seml_audit'),('msh','05_msh_audit')]:
            value=baseline['scores'][key]
            if type(value) not in (int,float) or not 0<=value<=100 or value!=data(stage)['score']:
                errors.append('invalid baseline score')
        if not fd['execution']['post_target_provided']:
            if fd['audit_context']!=baseline['audit_context'] or fd['reliability_preflight']!=baseline['reliability_preflight']:
                errors.append('baseline context mismatch')
            if fd['scores']['msh_domains']!=data('05_msh_audit')['domain_scores']:
                errors.append('MSH domains mismatch')
            if any(fd['scores'][k]!=v for k,v in baseline['scores'].items()):
                errors.append('baseline aggregate mismatch')
            if fd['fingerprint']!=data('00_inventory')['target_fingerprint']: errors.append('fingerprint mismatch')
            for phase,name in [('seml','02_seml_audit'),('msh','05_msh_audit')]:
                if fd['scores'][phase]!=data(name)['score']: errors.append('phase score mismatch')
        public=public_sanitize(fd)
        if public!=data('10_public_benchmark'): errors.append('public JSON mismatch')
        if public_markdown(public)!=(out/'PUBLIC_BENCHMARK.md').read_text(encoding='utf8'): errors.append('public Markdown mismatch')
    except Exception as exc:
        errors.append('semantic validation failed: '+str(exc))
    rp=fd.get('reliability_profile',{})
    dims=rp.get('dimensions',{})
    expected={'project_intent_maturity','context_efficiency','authority_quality','structural_reliability','seml','msh','testability','delivery_integrity'}
    if set(dims)!=expected: errors.append('final benchmark reliability profile is incomplete')
    if not rp.get('non_compensatory'): errors.append('reliability profile must be non_compensatory')
if errors:
    print('\n'.join(errors)); raise SystemExit(1)
print(f"PASS: 11 JSON artifacts + 2 reports validated; Reliability Envelope complete; mode={modes[0] if modes else 'UNKNOWN'}; public payload sanitized.")
