from controls import controls
from assurance import decision, verify
from audit_context import HOSTS, audit_context
from pathlib import Path
import argparse, json, subprocess, sys
from collections import Counter
from auditor_core import *

ORDER=['00_inventory','01_baseline','02_seml_audit','03_seml_remediation','04_seml_validation','05_msh_audit','06_msh_remediation','07_msh_validation','08_regression','09_final_benchmark','10_public_benchmark']

def analyze(target: Path, project_brief_text=None, hosts=()):
    root=target.resolve()
    for entry in root.rglob('*'):
        if entry.is_symlink() or getattr(entry,'is_junction',lambda:False)() or not entry.resolve().is_relative_to(root):
            raise ValueError('Linked resources require an isolated snapshot before review')
    inv,texts=inventory(target); files=inv['files']
    lint=prompt_lint(files,texts)
    extra,coverage=controls(target,texts,hosts)
    lint.extend(extra)
    sg=state_graph(files,texts)
    auth=authority_audit(files,texts)
    fac=factor_audit(files,texts)
    var=variation_audit(files,texts)
    dag=dependency_dag(target,files,texts)
    pim=project_intent_maturity(files,texts,project_brief_text)
    ce=context_efficiency_audit(target,files,texts,lint,dag)
    aq=authority_quality_audit(files,texts,auth)
    sr=structural_reliability_audit(files,texts,sg,dag)
    tst=testability_audit(files,texts)
    di=delivery_integrity_audit(files,texts,dag)
    seml=seml_score(sg)
    msh,domains=msh_score(lint,auth,fac,var,dag)
    envelope_findings=pim['findings']+ce['findings']+aq['findings']+sr['findings']+tst['findings']+di['findings']
    findings=lint+sg['findings']+auth['findings']+fac['findings']+var['findings']+dag['findings']+envelope_findings
    overall=round(DEFAULTS['weights']['seml']*seml+DEFAULTS['weights']['msh']*msh,1)
    return {'coverage':coverage,'inventory':inv,'lint':lint,'state_graph':sg,'authority':auth,'factors':fac,'variation':var,'dag':dag,
            'pim':pim,'context_efficiency':ce,'authority_quality':aq,'structural_reliability':sr,
            'testability':tst,'delivery_integrity':di,
            'seml_score':seml,'msh_score':msh,'msh_domains':domains,'findings':findings,'overall':overall}

def write_json(out,name,data,mode):
    (out/f'{name}.json').write_text(json.dumps(artifact(name,data,mode),indent=2,ensure_ascii=False)+'\n',encoding='utf-8')

def validation_payload(mode, phase, pre_score, post=None, post_findings=None):
    if mode=='audit-only': return {'mode':mode,'status':'NOT_APPLICABLE','reason':'audit-only forbids remediation mutation.','before_score':pre_score}
    if mode=='audit-and-propose': return {'mode':mode,'status':'PENDING','reason':'audit-and-propose creates a plan but does not authorize a post-change state.','before_score':pre_score}
    if post is None: return {'mode':mode,'status':'PENDING','reason':'Remediation is authorized but no post-remediation target was supplied to the deterministic validator.','before_score':pre_score}
    if phase=='seml': score=post['seml_score']; findings=post['state_graph']['findings']; ok=score>=pre_score and not any(f['severity'] in {'P0','P1'} for f in findings)
    else: score=post['msh_score']; findings=post_findings or []; ok=score>=pre_score and not any(f['severity']=='P0' for f in findings)
    return {'mode':mode,'status':'PASS' if ok else 'FAIL','before_score':pre_score,'after_score':score,'delta':round(score-pre_score,1),'remaining_findings':findings}

def regression_payload(mode, pre, post):
    if mode=='audit-only': return {'mode':mode,'status':'NOT_APPLICABLE','reason':'No remediation is performed in audit-only.','resolved_count':0,'introduced_count':0,'unchanged_count':len(pre['findings']),'new_high_severity':[]}
    if mode=='audit-and-propose': return {'mode':mode,'status':'PENDING','reason':'No mutation is permitted in audit-and-propose.','resolved_count':0,'introduced_count':0,'unchanged_count':len(pre['findings']),'new_high_severity':[]}
    if post is None: return {'mode':mode,'status':'PENDING','reason':'No post-remediation target supplied.','resolved_count':0,'introduced_count':0,'unchanged_count':len(pre['findings']),'new_high_severity':[]}
    reg=compare_findings(pre['findings'],post['findings']); reg['mode']=mode
    reg['score_delta']={'overall':round(post['overall']-pre['overall'],1),'seml':round(post['seml_score']-pre['seml_score'],1),'msh':round(post['msh_score']-pre['msh_score'],1)}
    return reg

def quality_check():
    config=DEFAULTS.get('quality_control',{})
    errors=[]
    if config.get('schema_version')!=1 or config.get('primary_entrypoint')!='scripts/run_audit.py':
        errors.append('quality_control must identify this file as the primary skill entrypoint')
    if set(config.get('commands',[]))!={'check','audit','validate','inventory','benchmark','evaluate'}:
        errors.append('quality_control command inventory does not match the primary entrypoint')
    policy=config.get('policy',{})
    required={
        'execution_mode_selection_required':True,
        'default_execution_mode':None,
        'audit_only_permits_mutation':False,
        'propose_mode_permits_mutation':False,
        'static_auditor_does_not_mutate_target':True,
        'output_must_be_outside_audited_target':True,
        'public_output_must_be_sanitized':True,
        'one_skill_command_entrypoint':True,
        'project_specific_configs_are_inputs_not_skill_controller_copies':True,
    }
    for key,value in required.items():
        if policy.get(key)!=value: errors.append(f'quality_control policy mismatch: {key}')
    if DEFAULTS.get('execution_modes',{}).get('selection_required') is not True or DEFAULTS.get('execution_modes',{}).get('default_mode') is not None:
        errors.append('execution-mode configuration must require explicit selection and have no default')
    modes=DEFAULTS.get('execution_modes',{}).get('modes',{})
    if modes.get('audit-only',{}).get('mutation_permitted') is not False or modes.get('audit-and-propose',{}).get('mutation_permitted') is not False:
        errors.append('non-mutating execution modes must remain non-mutating')
    profiles=DEFAULTS.get('report_profiles',{})
    if profiles.get('compact',{}).get('allowed_modes')!=['audit-only'] or profiles.get('compact',{}).get('same_analysis_phases_as_full') is not True or profiles.get('compact',{}).get('target_mutation_permitted') is not False:
        errors.append('compact report profile must preserve analysis phases and remain audit-only/non-mutating')
    for folder in ('config','schemas','examples'):
        for path in (ROOT/folder).rglob('*.json'):
            try: json.loads(path.read_text(encoding='utf-8-sig'))
            except (OSError,ValueError) as exc: errors.append(f'invalid JSON {path.relative_to(ROOT)}: {exc}')
    if not (ROOT/'scripts/run_audit.py').is_file(): errors.append('primary controller is missing')
    if errors:
        print(json.dumps({'status':'FAIL','errors':errors},indent=2)); return 1
    try:
        from validate_distribution import validate
        dist_errors=validate(ROOT)
    except Exception as exc:
        dist_errors=[f'distribution validator failed: {exc}']
    if dist_errors:
        print(json.dumps({'status':'FAIL','errors':dist_errors},indent=2)); return 1
    command=[sys.executable,*config.get('test_command',[])]
    result=subprocess.run(command,cwd=ROOT)
    if result.returncode:
        return result.returncode
    print(json.dumps({'status':'PASS','entrypoint':'scripts/run_audit.py','distribution':'PASS','test_command':command},indent=2))
    return 0

def audit_main(argv=None):
    ap=argparse.ArgumentParser(description='Audit an LLM system with Reliability Envelope + SEML + MSH.')
    ap.add_argument('--host',choices=HOSTS+('unknown',),help='Active client, independent of the model.')
    ap.add_argument('--standard',choices=HOSTS,action='append',help='Repeat for multiple review platforms.')
    ap.add_argument('target'); ap.add_argument('--mode',required=True,choices=EXECUTION_MODES,help='Mandatory execution contract; no default is inferred.')
    ap.add_argument('--profile',choices=['full','compact'],default='full',help='Output profile. compact is presentation-only, runs the full audit, and is allowed only for audit-only.')
    ap.add_argument('--post-target',help='Allowed only with audit-and-remediate; authorized post-change system.')
    ap.add_argument('--project-brief',help='Optional text/Markdown brief used only to evaluate Project Intent Maturity; it does not become target authority automatically.')
    ap.add_argument('--output',default='audit-output'); ap.add_argument('--public-label',help='Deprecated. Ignored to protect private identifiers.'); args=ap.parse_args(argv)
    context=audit_context(args.host,args.standard)
    mode=args.mode; policy=execution_policy(mode)
    if args.profile=='compact' and mode!='audit-only': ap.error('--profile compact is available only with --mode audit-only')
    if args.post_target and mode!='audit-and-remediate': ap.error('--post-target is only valid with --mode audit-and-remediate')
    target=Path(args.target)
    if not target.exists() or not target.is_dir(): raise SystemExit('target must be an existing directory')
    brief_text=None
    if args.project_brief:
        bp=Path(args.project_brief)
        if not bp.exists() or not bp.is_file(): raise SystemExit('--project-brief must be an existing file')
        brief_text=safe_read(bp)
    out=Path(args.output).resolve()
    roots=[target.resolve()]
    if args.post_target: roots.append(Path(args.post_target).resolve())
    if any(out==r or r in out.parents for r in roots):
        ap.error('--output must be outside the audited target(s)')
    if out.exists() and any(p.is_symlink() or getattr(p,'is_junction',lambda:False)() for p in out.iterdir()):
        ap.error('Use an isolated output folder without linked files')
    out.mkdir(parents=True,exist_ok=True)
    if args.profile=='compact' and any(out.iterdir()):
        ap.error('--profile compact requires an empty output directory to prevent stale full-package artifacts')

    # Reliability Preflight, SEML and MSH are all measured against the same immutable pre-remediation state.
    pre=analyze(target,brief_text,context["standards"])
    post=None
    if args.post_target:
        postp=Path(args.post_target)
        if not postp.exists() or not postp.is_dir(): raise SystemExit('--post-target must be an existing directory')
        post=analyze(postp,brief_text,context["standards"])

    preflight={'project_intent_maturity':pre['pim'],'context_efficiency':pre['context_efficiency'],'authority_quality':pre['authority_quality'],'structural_reliability':pre['structural_reliability']}
    baseline={'audit_context':dict(context,checks=pre['coverage']),'mode':mode,'scores':{'seml':pre['seml_score'],'msh':pre['msh_score'],'overall':pre['overall']},'reliability_preflight':preflight,
      'severity_counts':severity_counts(pre['findings']),'finding_count':len(pre['findings']),
      'dependency':{'nodes':pre['dag']['node_count'],'edges':pre['dag']['edge_count'],'cycles':len(pre['dag']['cycles'])},
      'authority_classes':pre['authority']['authority_classes'],
      'baseline_integrity':{'preflight_seml_msh_completed_before_remediation':True,'target_fingerprint':pre['inventory']['target_fingerprint']}}
    if args.profile=='full':
        write_json(out,'00_inventory',pre['inventory'],mode)
        write_json(out,'01_baseline',baseline,mode)

    seml_data={'mode':mode,'score':pre['seml_score'],'state_graph':pre['state_graph'],'findings':pre['state_graph']['findings']}
    msh_findings=pre['lint']+pre['authority']['findings']+pre['factors']['findings']+pre['variation']['findings']+pre['dag']['findings']
    msh_data={'mode':mode,'score':pre['msh_score'],'domain_scores':pre['msh_domains'],'prompt_lint':pre['lint'],'authority':pre['authority'],'factor_audit':pre['factors'],'variation_audit':pre['variation'],'dependency_dag':pre['dag'],'findings':msh_findings}
    seml_rem=remediation_artifact(pre['state_graph']['findings']+pre['pim']['findings'],'seml',mode,post is not None)
    seml_val=validation_payload(mode,'seml',pre['seml_score'],post)
    msh_rem=remediation_artifact(msh_findings+pre['context_efficiency']['findings']+pre['authority_quality']['findings']+pre['structural_reliability']['findings'],'msh',mode,post is not None)
    post_msh_findings=None
    if post: post_msh_findings=post['lint']+post['authority']['findings']+post['factors']['findings']+post['variation']['findings']+post['dag']['findings']
    msh_val=validation_payload(mode,'msh',pre['msh_score'],post,post_msh_findings)
    reg=regression_payload(mode,pre,post)
    if args.profile=='full':
        write_json(out,'02_seml_audit',seml_data,mode)
        write_json(out,'03_seml_remediation',seml_rem,mode)
        write_json(out,'04_seml_validation',seml_val,mode)
        write_json(out,'05_msh_audit',msh_data,mode)
        write_json(out,'06_msh_remediation',msh_rem,mode)
        write_json(out,'07_msh_validation',msh_val,mode)
        write_json(out,'08_regression',reg,mode)

    cur=post if (mode=='audit-and-remediate' and post is not None) else pre
    c=severity_counts(cur['findings']); legacy_gate=gate(cur['overall'],cur['seml_score'],cur['msh_score'],cur['findings'],reg['status'])
    profile=reliability_profile(cur['pim'],cur['context_efficiency'],cur['authority_quality'],cur['structural_reliability'],cur['seml_score'],cur['msh_score'],cur['testability'],cur['delivery_integrity'],cur['findings'],reg['status'])
    themes=[k.replace('_',' ') for k,_ in Counter(f['category'] for f in cur['findings']).most_common(7)]
    if mode=='audit-only': remediation_state='SKIPPED_BY_MODE'
    elif mode=='audit-and-propose': remediation_state='PROPOSED_NOT_EXECUTED'
    elif post is None: remediation_state='READY_FOR_EXECUTION'
    else: remediation_state='POST_TARGET_VALIDATED' if reg['status']=='PASS' else 'POST_TARGET_FAILED_REGRESSION'
    final={'audit_context':context,'fingerprint':cur['inventory']['target_fingerprint'],'execution':{'mode':mode,'mutation_permitted':bool(policy['mutation_permitted']),'plan_generated':bool(policy['generate_execution_plan']),'post_target_provided':post is not None,'project_brief_supplied':bool(brief_text),'static_engine_mutated_target':False,'all_prechange_audits_completed_before_remediation':True,'both_audit_phases_completed_before_remediation':True,'remediation_state':remediation_state},
      'scores':{'overall':cur['overall'],'legacy_overall':cur['overall'],'seml':cur['seml_score'],'msh':cur['msh_score'],'msh_domains':cur['msh_domains']},
      'reliability_profile':profile,'reliability_preflight':{'project_intent_maturity':cur['pim'],'context_efficiency':cur['context_efficiency'],'authority_quality':cur['authority_quality'],'structural_reliability':cur['structural_reliability']},
      'reliability_postflight':{'testability':cur['testability'],'delivery_integrity':cur['delivery_integrity']},
      'severity_counts':c,'release_gate':legacy_gate,'regression':reg,
      'metrics':{'inventory':cur['inventory']['totals'],'scan_seconds':cur['inventory']['scan_seconds'],'dependency_nodes':cur['dag']['node_count'],'dependency_edges':cur['dag']['edge_count'],'authority_classes':len(cur['authority']['authority_classes']),'raw_source_count':cur['authority_quality']['raw_source_count']},
      'generalized_themes':themes,'findings':cur['findings'],'remediation_summary':{'seml_items':len(seml_rem['items']),'msh_items':len(msh_rem['items']),'state':remediation_state}}
    context['checks']=cur['coverage']
    final['runtime_status']='NOT_EVALUATED'
    final['release_gate']=legacy_gate=decision(final['scores'],cur['findings'],reg['status'],profile)
    verify(final)
    if args.profile=='compact':
        compact={'schema_version':1,'report_profile':'compact','execution_mode':mode,
          'target_fingerprint':cur['inventory']['target_fingerprint'],'scores':final['scores'],
          'reliability_profile':profile,'reliability_preflight':final['reliability_preflight'],
          'reliability_postflight':final['reliability_postflight'],'severity_counts':c,
          'finding_count':len(cur['findings']),'findings':cur['findings'],'release_gate':legacy_gate,
          'inventory':cur['inventory']['totals'],
          'analysis_phases':{'reliability_preflight':True,'seml':True,'msh':True,'testability':True,'delivery_integrity':True,'target_mutated':False}}
        compact['audit_context']=context
        compact['runtime_status']='NOT_EVALUATED'
        verify(compact)
        (out/'COMPACT_REPORT.json').write_text(json.dumps(compact,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(json.dumps({'output':str(out),'execution_mode':mode,'report_profile':'compact','finding_count':len(cur['findings']),'reliability_status':profile['overall_status'],'public_sanitization':'NOT_APPLICABLE'},indent=2))
        return 0
    write_json(out,'09_final_benchmark',final,mode)
    public=public_sanitize(final,args.public_label); violations=validate_public_payload(public)
    if violations: raise SystemExit('Public sanitizer validation failed: '+', '.join(violations))
    write_json(out,'10_public_benchmark',public,mode)

    private=['# Private Reliability Audit Report','',f'## Mode: **{mode}**','', '## Reliability profile','',f"- Diagnostic composite (non-compensatory): **{profile['diagnostic_composite']}**",f"- Overall status: **{profile['overall_status']}**",f"- Execution readiness: **{profile['execution_readiness']['status']}**",f"- Release readiness: **{profile['release_readiness']['status']}**",'']
    private += ['## Audit context', '', f"Execution OS: {context['execution_os']} | Host: {context['host']} ({context['host_basis']}) | Standards: {', '.join(context['standards']) or 'undecided'} | Platform review pending", '']
    private += ['Static evidence only. Runtime behavior has not been tested.', '']
    for host,row in cur['coverage'].items():
        private.append(f"- {host}: {row['status']}, skills inspected: {row['skills_inspected']}, manifest present: {row['manifest_present']}")
    for k,v in profile['dimensions'].items(): private.append(f"- {k}: **{v['score']} / {v['status']}**" + (f" / {v.get('level')}" if v.get('level') else ''))
    private += ['', '## Important interpretation','', '- Raw source count is descriptive only; it never directly raises Authority Quality.', '- The diagnostic composite cannot compensate for a BLOCKING gate.', '- Project Intent Maturity measures externalized project definition, not the intelligence or expertise of the user.','', '## Severity counts','']+[f'- {k}: {v}' for k,v in c.items()]+['','## Priority findings','']
    for f in sorted(cur['findings'],key=lambda x:({'P0':0,'P1':1,'P2':2,'P3':3}.get(x['severity'],9),x['rule']))[:120]:
        loc=f" — `{f.get('path')}`" if f.get('path') else ''; private.append(f"- **{f['severity']} {f['rule']}**{loc}: {f['message']}")
    private += ['', '## Discovery questions',''] + ([f"- {q}" for q in cur['pim']['discovery_questions']] if cur['pim']['discovery_questions'] else ['- none'])
    (out/'PRIVATE_REPORT.md').write_text('\n'.join(private)+'\n',encoding='utf-8')

    (out/'PUBLIC_BENCHMARK.md').write_text(public_markdown(public),encoding='utf-8')
    print(json.dumps({'output':str(out),'execution_mode':mode,'remediation_state':remediation_state,'reliability_profile':profile,'legacy_release_gate':legacy_gate['status'],'regression':reg['status'],'public_sanitization':'PASS'},indent=2))
    return 0

def main():
    argv=sys.argv[1:]
    if argv and argv[0]=='benchmark':
        from fixture_suite import benchmark
        result=benchmark()
        print(json.dumps(result,indent=2))
        return int(bool(result['failures']))
    if argv and argv[0]=='evaluate':
        from evidence import evaluate
        ap=argparse.ArgumentParser(description='Analyze private, labeled offline JSONL trials.')
        ap.add_argument('trials')
        args=ap.parse_args(argv[1:])
        try:
            print(json.dumps(evaluate(args.trials),indent=2,allow_nan=False))
        except (KeyError,ValueError,TypeError,AttributeError,OSError,OverflowError):
            ap.error('Invalid or unavailable trials. Check references/evaluation.md.')
        return 0
    if argv and argv[0]=='check':
        return quality_check()
    if argv and argv[0]=='validate':
        ap=argparse.ArgumentParser(description='Validate the canonical audit artifact package.')
        ap.add_argument('output'); args=ap.parse_args(argv[1:])
        return subprocess.run([sys.executable,str(Path(__file__).with_name('validate_artifacts.py')),str(Path(args.output).resolve())],cwd=ROOT).returncode
    if argv and argv[0]=='inventory':
        ap=argparse.ArgumentParser(description='Create a read-only target inventory; this never authorizes deletion.')
        ap.add_argument('target'); ap.add_argument('--output',required=True); args=ap.parse_args(argv[1:])
        return subprocess.run([sys.executable,str(Path(__file__).with_name('inventory_artifacts.py')),str(Path(args.target).resolve()),'--output',str(Path(args.output).resolve())],cwd=ROOT).returncode
    if argv and argv[0]=='audit':
        argv=argv[1:]
    return audit_main(argv)

if __name__=='__main__': raise SystemExit(main())
