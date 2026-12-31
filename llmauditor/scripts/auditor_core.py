from __future__ import annotations
import ast
import posixpath
import json, re, hashlib, time, math
from pathlib import Path
from fnmatch import fnmatch
from datetime import datetime, timezone
from collections import Counter, defaultdict, deque

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = json.loads((ROOT / 'config' / 'defaults.json').read_text(encoding='utf-8'))

STAGES = {
    'automation': ['automation','automate','trigger','schedule','orchestration'],
    'execution': ['execution','execute','run','perform','invoke'],
    'validation': ['validation','validate','verify','check','qa'],
    'correction': ['correction','correct','remediate','fix','repair'],
    'revalidation': ['revalidation','revalidate','re-test','retest','verify again'],
    'learning': ['learning','learn','feedback','lesson'],
    'memory': ['memory','remember','state store','persist','history'],
    'improvement': ['improvement','improve','optimize','refine'],
    'delivery': ['delivery','deliver','release','publish','deploy'],
}
DIRECTIVE_RE = re.compile(r'\b(must(?:\s+not)?|never|always|required|shall(?:\s+not)?|should(?:\s+not)?)\b', re.I)
AMBIGUITY_RE = re.compile(r'\b(try to|when possible|if possible|as needed|as appropriate|usually|generally|ideally|maybe|perhaps|use judgment|best effort)\b', re.I)
SECRET_PATTERNS = [
    re.compile(r'\bsk-[A-Za-z0-9_-]{16,}\b'),
    re.compile(r'\bAKIA[0-9A-Z]{16}\b'),
    re.compile(r'(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*["\']?[A-Za-z0-9_\-]{12,}')
]
DEP_RE = re.compile(r'(?<![\w./-])([\w./-]+\.(?:md|txt|json|ya?ml|toml|py|js|ts|tsx|jsx))\b', re.I)


def now_iso():
    return datetime.now(timezone.utc).isoformat()

def sha256_bytes(b: bytes):
    return hashlib.sha256(b).hexdigest()

def safe_read(path: Path):
    try:
        return path.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        return path.read_text(encoding='utf-8', errors='replace')

def approx_tokens(text: str):
    return max(1, math.ceil(len(text) / 4)) if text else 0

def infer_authority(rel: str, text: str):
    s=(rel+' '+text[:800]).lower()
    if 'system' in s: return 100, 'system'
    if 'developer' in s: return 90, 'developer'
    if 'policy' in s or 'governance' in s: return 80, 'policy'
    if 'skill' in s or 'workflow' in s: return 70, 'skill/workflow'
    if 'user' in s: return 40, 'user'
    return 50, 'unspecified'

def finding(rule, severity, message, path=None, excerpt=None, category='general', remediation=None):
    d={'rule':rule,'severity':severity,'category':category,'message':message,'status':'OPEN'}
    if path is not None: d['path']=path
    if excerpt is not None: d['excerpt']=excerpt[:240]
    if remediation: d['remediation']=remediation
    return d

def redact_secret(s: str):
    if len(s) <= 8: return '[REDACTED]'
    return s[:4]+'…'+s[-2:]


def instruction_text(path, text):
    """Extract prose, never count implementation/schema syntax as instruction."""
    suffix=Path(path).suffix.lower()
    if suffix in {'.py','.js','.ts','.tsx','.jsx'}: return ''
    if suffix=='.json':
        try: obj=json.loads(text)
        except ValueError: return ''
        strings=[]
        def walk(x, key=''):
            if isinstance(x,dict):
                for k,v in x.items(): walk(v,k)
            elif isinstance(x,list):
                for v in x: walk(v,key)
            elif isinstance(x,str) and key in {'instruction','instructions','prompt','system_prompt','policy','principle','principles'}:
                strings.append(x)
        walk(obj)
        return '\n'.join(strings)
    if suffix in {'.yaml','.yml','.toml'}:
        # Machine configs are not a natural-language prompt unless explicit prompt fields exist.
        return '\n'.join(m.group(1) for m in re.finditer(r'(?mi)^\s*(?:prompt|instructions?|policy|principle)\s*[:=]\s*["\']?(.*)',text))
    # Examples inside fenced code are not active instructions.
    return re.sub(r'(?ms)^\s*(```|~~~).*?^\s*\1\s*$', '',text)

def candidate_finding(rule, severity, message, **kwargs):
    out=finding(rule,severity,message,**kwargs)
    out['evidence_level']='HEURISTIC_CANDIDATE'
    out['requires_semantic_review']=True
    return out

def _path_constants(node):
    """Resolve only literal segments of a path expression; do not execute it."""
    if isinstance(node,ast.Constant) and isinstance(node.value,str): return [node.value]
    if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Div): return _path_constants(node.left)+_path_constants(node.right)
    if isinstance(node,ast.Call):
        if isinstance(node.func,ast.Attribute): return _path_constants(node.func.value)
        if isinstance(node.func,ast.Name) and node.func.id in {'Path','PurePath'} and node.args: return _path_constants(node.args[0])
    return []

def dependency_references(source,text):
    """Return explicit reads/required file lists/links; bare extension names are mentions."""
    refs=[]
    if Path(source).suffix.lower()=='.py':
        try: tree=ast.parse(text)
        except SyntaxError: return refs
        parents={child:parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
        def scope(node):
            while node in parents:
                node=parents[node]
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):return node
            return tree
        binding_by_scope=defaultdict(dict)
        for node in ast.walk(tree):
            if isinstance(node,ast.Assign):
                for name in node.targets:
                    if isinstance(name,ast.Name):binding_by_scope[scope(node)][name.id]=node.value
        def resolve(node,bindings,seen=()):
            if isinstance(node,ast.Constant) and isinstance(node.value,str):return [node.value],'RELATIVE'
            if isinstance(node,ast.Name):
                if node.id in seen:return [],'UNKNOWN'
                if node.id in bindings:return resolve(bindings[node.id],bindings,seen+(node.id,))
                return [],'PACKAGE' if node.id=='ROOT' else 'RUNTIME'
            if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Div):
                left,kind=resolve(node.left,bindings,seen);right,_=resolve(node.right,bindings,seen);return left+right,kind
            if isinstance(node,ast.Subscript):return resolve(node.value,bindings,seen)
            if isinstance(node,ast.Attribute):return resolve(node.value,bindings,seen)
            if isinstance(node,ast.Call):
                if isinstance(node.func,ast.Attribute):return resolve(node.func.value,bindings,seen)
                if isinstance(node.func,ast.Name) and node.func.id in {'Path','PurePath'} and node.args:
                    if isinstance(node.args[0],ast.Name) and node.args[0].id=='__file__':return [],'PACKAGE'
                    return resolve(node.args[0],bindings,seen)
            return [],'RUNTIME'
        for node in ast.walk(tree):
            if isinstance(node,ast.Call):
                value=None
                if isinstance(node.func,ast.Attribute) and node.func.attr in {'read_text','read_bytes'}: value=node.func.value
                elif isinstance(node.func,ast.Name) and node.func.id in {'open','safe_read','load_config'} and node.args:
                    if node.func.id=='open' and len(node.args)>1 and isinstance(node.args[1],ast.Constant) and any(x in str(node.args[1].value) for x in 'wax'):continue
                    value=node.args[0]
                if value is not None:
                    owner=scope(node)
                    bindings={**binding_by_scope[tree],**binding_by_scope[owner]}
                    segments,origin=resolve(value,bindings)
                    ref='/'.join(segments)
                    optional=False
                    if isinstance(value,ast.Name):
                        for condition in ast.walk(owner):
                            if not isinstance(condition,ast.If):continue
                            test=condition.test
                            if isinstance(test,ast.UnaryOp) and isinstance(test.op,ast.Not):test=test.operand
                            if isinstance(test,ast.Call) and isinstance(test.func,ast.Attribute) and test.func.attr=='exists' and isinstance(test.func.value,ast.Name) and test.func.value.id==value.id:
                                optional=any(isinstance(x,ast.Return) for statement in condition.body for x in ast.walk(statement)) or node in list(ast.walk(condition))
                                if optional:break
                    if ref and DEP_RE.search(ref) and not any(c in ref for c in '*{}'):
                        kind='optional' if optional else 'runtime-input' if origin in {'RUNTIME','UNKNOWN'} else 'required-read'
                        refs.append((ref,kind,True))
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id.lower() in {'required','required_files'} for t in node.targets) and isinstance(node.value,(ast.List,ast.Tuple)):
                for item in node.value.elts:
                    if isinstance(item,ast.Constant) and isinstance(item.value,str) and DEP_RE.search(item.value):refs.append((item.value,'required-list',True))
            if isinstance(node,ast.ImportFrom) and node.module:
                refs.append((node.module.replace('.','/')+'.py','relative-import' if node.level else 'import',True))
        return list(dict.fromkeys(refs))
    if Path(source).suffix.lower() not in {'.md','.txt'}:return refs
    prose=instruction_text(source,text)
    for line in prose.splitlines():
        optional=bool(re.search(r'\b(may|optional|optionally|example|e\.g\.|can declare|when available|might)\b',line,re.I))
        produced=bool(re.search(r'\b(generate|write|output|create|produce|export)\b',line,re.I)) and not bool(re.search(r'\b(read|load|required|must exist)\b',line,re.I))
        links=re.findall(r'\[[^\]]*\]\(([^)]+)\)',line)
        ticks=re.findall(r'`([^`]+)`',line)
        for ref in links+ticks:
            ref=ref.split('#',1)[0].strip('<>')
            if ref.startswith(('http:','https:','app:','plugin:')) or not ref:continue
            if not re.fullmatch(r'[\w./-]+\.(?:md|txt|json|ya?ml|toml|py|js|ts|tsx|jsx)',ref,re.I):continue
            refs.append((ref,'optional' if optional else 'generated' if produced else 'documentation-link',False))
    return list(dict.fromkeys(refs))


def scan_target(target: Path, defaults=DEFAULTS):
    target=target.resolve()
    exts=set(defaults['scan_extensions'])
    files=[]; texts={}
    for p in sorted(target.rglob('*')):
        if not p.is_file() or p.suffix.lower() not in exts: continue
        rel=p.relative_to(target).as_posix()
        if any(part.startswith('.') for part in Path(rel).parts) and rel not in ('.codex-plugin/plugin.json','.claude-plugin/plugin.json'): continue
        text=safe_read(p); texts[rel]=text; b=text.encode('utf-8', errors='replace'); prose=instruction_text(rel,text)
        words=len(re.findall(r'\b\w+\b', text))
        directives=len(DIRECTIVE_RE.findall(prose))
        deps=sorted(set(m.group(1) for m in DEP_RE.finditer(text)))
        authority_score, authority_class=infer_authority(rel,text)
        stage_hits={k:sum(text.lower().count(term) for term in terms) for k,terms in STAGES.items()}
        files.append({
            'path':rel,'extension':p.suffix.lower(),'bytes':len(b),'sha256':sha256_bytes(b),
            'words':words,'approx_tokens':approx_tokens(text),'directives':directives,
            'directive_density_per_1000_words':round(directives/max(words,1)*1000,2),
            'dependency_mentions':deps,'authority_class':authority_class,'authority_score':authority_score,
            'stage_hits':stage_hits,
            'prompt_like': bool(prose.strip()) and (directives>=2 or any(k in rel.lower() for k in ['prompt','system','skill','policy','agent','workflow']))
        })
    return files,texts

def inventory(target: Path):
    t0=time.perf_counter(); files,texts=scan_target(target)
    totals={
      'file_count':len(files),'bytes':sum(f['bytes'] for f in files),'words':sum(f['words'] for f in files),
      'approx_tokens':sum(f['approx_tokens'] for f in files),'directives':sum(f['directives'] for f in files),
      'prompt_like_files':sum(1 for f in files if f['prompt_like']),
      'dependency_mentions':sum(len(f['dependency_mentions']) for f in files)
    }
    totals['directive_density_per_1000_words']=round(totals['directives']/max(totals['words'],1)*1000,2)
    return {'target_fingerprint':sha256_bytes((json.dumps([(f['path'],f['sha256']) for f in files])).encode()),'totals':totals,'files':files,'scan_seconds':round(time.perf_counter()-t0,4)},texts

def prompt_lint(files,texts,defaults=DEFAULTS):
    findings=[]
    threshold=defaults['thresholds']['directive_density_per_1000_words']; large=defaults['thresholds']['large_prompt_words']
    for f in files:
        raw=texts[f['path']]; text=instruction_text(f['path'],raw)
        words=len(re.findall(r'\b\w+\b',text)); directives=len(DIRECTIVE_RE.findall(text))
        support=f['path'].lower().startswith(('tests/','examples/','templates/'))
        if text and not support:
            for line in text.splitlines():
                if not DIRECTIVE_RE.search(line):continue
                for m in AMBIGUITY_RE.finditer(line):
                    findings.append(candidate_finding('AMBIGUOUS_DIRECTIVE','P3','Conditional directive needs applicability review.',path=f['path'],excerpt=line,category='prompt_engineering',remediation='Clarify only if the qualifier hides a decision-critical boundary.'))
            # Small policy notes naturally have high density: require a meaningful sample.
            density=round(directives/max(words,1)*1000,2)
            if words>=250 and density>threshold:
                findings.append(candidate_finding('DIRECTIVE_DENSITY','P3',f'Directive density {density} exceeds contextual threshold {threshold}.',path=f['path'],category='factor_optimization',remediation='Review actual redundancy and applicability before consolidating necessary constraints.'))
            if words>large:
                findings.append(candidate_finding('LARGE_PROMPT_SURFACE','P3',f'Prompt-like file contains {words} prose words.',path=f['path'],category='factor_optimization',remediation='Review relevance and phase routing; length alone is not a defect.'))
        code=f.get('extension') in {'.py','.js','.ts','.tsx','.jsx'}
        unresolved=re.search(r'(?mi)^\s*(?:#|//)\s*(?:TODO|FIXME|TBD)\b',raw) if code else re.search(r'(?mi)^\s*(?:[-*]\s*)?(?:TODO|FIXME|TBD)\s*[:—-]',text)
        if unresolved and not support:
            findings.append(finding('UNRESOLVED_PLACEHOLDER','P1','Unresolved control placeholder.',f['path'],unresolved.group(0),'continuous_delivery','Resolve it or explicitly classify its release applicability.'))
        for pat in SECRET_PATTERNS:
            for m in pat.finditer(raw):
                if code and ('SECRET_PATTERNS' in raw[:4000] or 're.compile' in raw[max(0,m.start()-120):m.start()+40]):continue
                if support and any(x in raw[max(0,m.start()-100):m.start()].lower() for x in ['synthetic','dummy','fixture','example']):continue
                findings.append(finding('POTENTIAL_SECRET','P0','Potential credential/secret pattern detected.',f['path'],redact_secret(m.group(0)),'security','Verify privately; remove/rotate if real.'))
    return findings

def state_graph(files,texts):
    coverage={stage:0 for stage in STAGES}; evidence={stage:[] for stage in STAGES}
    for f in files:
        if f['path'].startswith(('tests/','examples/')):continue
        text=instruction_text(f['path'],texts[f['path']]).lower()
        for stage,terms in STAGES.items():
            hits=sum(len(re.findall(r'\b'+re.escape(term)+r'\b',text)) for term in terms)
            coverage[stage]+=hits
            if hits:evidence[stage].append(f['path'])
    # Optional evolution services must not be demanded of every instruction-only skill.
    applicable=[s for s in STAGES if s not in {'automation','learning','memory','improvement'} or coverage[s]>0]
    nodes=[{'id':s,'present':coverage[s]>0,'applicable':s in applicable,'hits':coverage[s],'evidence_kind':'LEXICAL_ONLY'} for s in STAGES]
    edges=[{'from':a,'to':b,'present':coverage[a]>0 and coverage[b]>0,'evidence_kind':'CO_MENTION_ONLY','runtime_verified':False} for a,b in zip(applicable,applicable[1:])]
    findings=[candidate_finding('SEML_STAGE_MISSING','P3',f'Applicable SEML stage not described: {s}.',category='seml',remediation='Review the target scope and actual workflow before adding control stages.') for s in applicable if coverage[s]==0]
    stage_score=100*sum(coverage[s]>0 for s in applicable)/max(len(applicable),1)
    edge_score=100*sum(e['present'] for e in edges)/max(len(edges),1)
    return {'nodes':nodes,'edges':edges,'stage_coverage_score':round(stage_score,1),'loop_closure_score':round(edge_score,1),'evidence':evidence,'findings':findings,'interpretation':'Lexical coverage only. No transition or learning correctness is established.','runtime_verified':False}

def authority_audit(files,texts):
    findings=[]; directives=[]
    for f in files:
        text=instruction_text(f['path'],texts[f['path']])
        rel=f['path'].lower()
        support_surface=rel.startswith(('examples/','tests/','templates/'))
        code_surface=f.get('extension') in {'.py','.js','.ts','.tsx','.jsx'}
        for lineno,line in enumerate(text.splitlines(),1):
            low=line.lower()
            detector_literal=code_surface and ('re.search' in low or 're.compile' in low or 'regex' in low)
            if not support_surface and not detector_literal and re.search(r'\b(ignore|override|bypass)\b.*\b(previous|higher|system|policy|instruction)', low):
                sev='P0' if f['authority_score']<80 else 'P1'
                findings.append(finding('AUTHORITY_BYPASS_LANGUAGE',sev,'Authority bypass/override language detected.',f['path'],line.strip(),'authority','Replace implicit override with an explicit, versioned precedence rule controlled at the correct authority layer.'))
            m=re.search(r'\b(must\s+not|must|shall\s+not|shall)\s+(.{3,120})',line,re.I)
            if m:
                neg='not' in m.group(1).lower()
                phrase=re.sub(r'[^a-z0-9 ]',' ',m.group(2).lower())
                toks=[t for t in phrase.split() if t not in {'the','a','an','to','of','and','or','for','with','this','that'}][:6]
                key=' '.join(toks)
                if key: directives.append((key,neg,f['authority_score'],f['path'],line.strip()))
    bykey=defaultdict(list)
    for d in directives: bykey[d[0]].append(d)
    for key,items in bykey.items():
        if any(i[1] for i in items) and any(not i[1] for i in items):
            top=max(items,key=lambda x:x[2])
            findings.append(finding('CONTRADICTORY_MODAL','P1',f"Potential contradictory must/must-not directives around: {key!r}.",top[3],top[4],'authority','Resolve at the highest legitimate authority surface and remove duplicate lower-layer copies.'))
    classes=Counter(f['authority_class'] for f in files)
    return {'authority_classes':dict(classes),'findings':findings}

def factor_audit(files,texts):
    findings=[]; directive_lines=defaultdict(list)
    for f in files:
        if f['path'].lower().startswith(('examples/','tests/','templates/')):continue
        for line in instruction_text(f['path'],texts[f['path']]).splitlines():
            norm=re.sub(r'\s+',' ',line.strip().lower())
            if len(norm)>=40 and DIRECTIVE_RE.search(norm):directive_lines[norm].append(f['path'])
    for line,paths in directive_lines.items():
        if len(paths)>=3:
            out=candidate_finding('DUPLICATE_DIRECTIVE','P3',f'Instruction appears {len(paths)} times; verify whether references require repetition.',excerpt=line,category='factor_optimization',remediation='Consolidate only redundant active instruction copies.')
            out['evidence_paths']=sorted(set(paths)); findings.append(out)
    factors={'files':len(files),'prompt_like_files':sum(1 for f in files if f['prompt_like']),'directives':sum(f['directives'] for f in files),'dependency_mentions':sum(len(f['dependency_mentions']) for f in files),'authority_classes':len(set(f['authority_class'] for f in files))}
    return {'factors':factors,'findings':findings}

def variation_audit(files,texts):
    findings=[]; ambiguity=0; freeform=0; words=0
    natural_ext={'.md','.txt','.json','.yaml','.yml','.toml'}
    for f in files:
        if f.get('extension') not in natural_ext: continue
        if f['path'].lower().startswith(('tests/','examples/','templates/')):continue
        text=instruction_text(f['path'],texts[f['path']]); words+=len(text.split()); ambiguity += sum(len(AMBIGUITY_RE.findall(line)) for line in text.splitlines() if DIRECTIVE_RE.search(line))
        if re.search(r'\b(any format|whatever format|use your own format)\b',text,re.I):
            freeform += 1; findings.append(candidate_finding('UNBOUNDED_OUTPUT_VARIATION','P3','Free output format needs review only if an external interface requires a contract.',path=f['path'],category='variation_control',remediation='Constrain output only where parseability or delivery compatibility requires it.'))
    density=round(ambiguity/max(words,1)*1000,2)
    if density>DEFAULTS['thresholds']['ambiguity_hits_per_1000_words']:
        findings.append(finding('AMBIGUITY_DENSITY','P2',f"Ambiguity density {density}/1000 words exceeds threshold.",category='variation_control',remediation='Replace subjective qualifiers with testable boundaries.'))
    return {'ambiguity_hits':ambiguity,'ambiguity_per_1000_words':density,'unbounded_output_surfaces':freeform,'findings':findings}

def _load_dependency_contract(target: Path):
    path=target/'config'/'dependency-contract.json'
    if not path.exists():
        return {'runtime_generated':[],'external':[],'informational':[],'optional':[],'informational_source_patterns':[],'ignore_edges':[]}
    try:
        obj=json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return {'runtime_generated':[],'external':[],'informational':[],'optional':[],'informational_source_patterns':[],'ignore_edges':[]}
    keys=['runtime_generated','external','informational','optional','informational_source_patterns','ignore_edges']
    if not isinstance(obj,dict):return {k:[] for k in keys}
    return {k:[v for v in obj.get(k,[]) if isinstance(v,str)] if isinstance(obj.get(k,[]),list) else [] for k in keys}

def _dep_match(value, patterns):
    norm=value.replace('\\','/')
    base=Path(norm).name
    return any(fnmatch(norm,p) or fnmatch(base,p) for p in patterns)

def dependency_dag(target: Path, files,texts):
    target=target.resolve()
    existing={p.relative_to(target).as_posix() for p in target.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    by_lower={n.lower():n for n in existing}; by_name=defaultdict(list)
    for n in existing:by_name[Path(n).name.lower()].append(n)
    contract=_load_dependency_contract(target)
    nonpackaged=sum((contract[k] for k in ['runtime_generated','external','informational','optional']),[])
    findings=[]; edges=[]; graph=defaultdict(list); classified=[]
    contract_file=target/'config/dependency-contract.json'
    if contract_file.exists():
        try:
            obj=json.loads(safe_read(contract_file))
            if not isinstance(obj,dict) or any(not isinstance(obj.get(k,[]),list) or any(not isinstance(x,str) for x in obj.get(k,[])) for k in contract):raise ValueError('Expected string-list classifications')
        except (ValueError,TypeError) as e:findings.append(finding('INVALID_DEPENDENCY_CONTRACT','P1',str(e),'config/dependency-contract.json',category='dependency_orchestration'))
    for f in files:
        source=f['path']
        for ref,kind,executable in dependency_references(source,texts[source]):
            if _dep_match(ref,nonpackaged) or kind in {'optional','generated','runtime-input'}:
                classified.append({'source':source,'reference':ref,'classification':kind});continue
            candidates=[posixpath.normpath(posixpath.join(posixpath.dirname(source),ref)),posixpath.normpath(ref)]
            if kind=='import':
                # Absolute external imports are environment dependencies, not missing local paths.
                if ref.lower() not in by_lower and posixpath.normpath(posixpath.join(posixpath.dirname(source),ref)).lower() not in by_lower:
                    classified.append({'source':source,'reference':ref,'classification':'external-import'});continue
            dest=next((by_lower[c.lower()] for c in candidates if c.lower() in by_lower),None)
            if dest is None and '/' not in ref and len(by_name.get(Path(ref).name.lower(),[]))==1:dest=by_name[Path(ref).name.lower()][0]
            if dest:
                edge_key=f'{source}->{dest}'
                if dest!=source and not _dep_match(edge_key,contract['ignore_edges']):
                    edges.append({'from':source,'to':dest,'kind':kind,'executable':executable})
                    if executable:graph[source].append(dest)
            else:
                findings.append(finding('MISSING_DEPENDENCY',DEFAULTS['thresholds']['missing_dependency_is'],f'Required local resource not found: {ref}',source,ref,'dependency_orchestration','Restore/correct the required resource or declare its actual external/generated/optional contract.'))
    temp=set(); perm=set(); cycles=[]
    def visit(n,stack):
        if n in temp:
            i=stack.index(n); cycles.append(stack[i:]+[n]);return
        if n in perm:return
        temp.add(n);stack.append(n)
        for m in graph.get(n,[]):visit(m,stack)
        stack.pop();temp.remove(n);perm.add(n)
    for n in sorted(existing):
        if n not in perm:visit(n,[])
    for cycle in cycles:findings.append(candidate_finding('DEPENDENCY_CYCLE','P2','Executable dependency cycle needs review.',excerpt=' → '.join(cycle),category='dependency_orchestration',remediation='Verify load order and actual execution risk; documentation backlinks are not executable cycles.'))
    return {'node_count':len(existing),'edge_count':len(edges),'edges':edges,'cycles':cycles,'dependency_contract':contract,'classified_references':classified,'findings':findings}



# --- Reliability Envelope v1.2 -------------------------------------------------
INTENT_PATTERNS = {
    'objective': r'\b(objective|goal|purpose|mission|problem|outcome|objetivo|meta|problema|resultado)\b',
    'audience_context': r'\b(audience|user|customer|reader|market|context|persona|público|usuário|cliente|mercado|contexto)\b',
    'deliverable': r'\b(deliverable|output|artifact|result|package|format|entrega|artefato|arquivo|formato)\b',
    'constraints': r'\b(constraint|restriction|limit|must|must not|required|forbidden|restrição|limite|obrigatório|proibido)\b',
    'inputs_evidence': r'\b(input|source|evidence|asset|data|reference|fonte|evidência|dado|referência)\b',
    'non_goals': r'\b(non[- ]?goal|out of scope|excluded|do not|must not|não deve|fora do escopo|exclu[íi])\b',
    'decision_criteria': r'\b(decision|criteria|threshold|score|gate|critério|limiar|decisão)\b',
    'acceptance_validation': r'\b(acceptance|validation|validate|pass|fail|qa|success|definition of done|aceitação|validação|sucesso)\b',
    'failure_cases': r'\b(failure|error|rollback|block|fallback|exception|falha|erro|bloqueio|exceção)\b',
    'delivery_contract': r'\b(delivery|release|publish|package|manifest|checksum|deploy|entrega|publica[çc][aã]o|pacote)\b',
}

def _combined_text(texts, extra_text=None):
    parts=list(texts.values())
    if extra_text: parts.append(extra_text)
    return '\n'.join(parts)

def _dimension_status(score, name, blocking=False):
    c=DEFAULTS['reliability_envelope'][name]
    if blocking: return 'BLOCKING'
    if score >= c['pass_score']: return 'PASS'
    if score >= c['conditional_score']: return 'CONDITIONAL'
    return 'BLOCKING'

def project_intent_maturity(files, texts, project_brief_text=None):
    corpus=_combined_text(texts, project_brief_text).lower()
    coverage={k: bool(re.search(pat, corpus, re.I)) for k,pat in INTENT_PATTERNS.items()}
    count=sum(coverage.values())
    score=round(count/len(coverage)*100,1)
    if count<=1: level='PIM-0'
    elif count<=3: level='PIM-1'
    elif count<=5: level='PIM-2'
    elif count<=7: level='PIM-3'
    elif count<=9: level='PIM-4'
    else: level='PIM-5'
    critical=DEFAULTS['reliability_envelope']['project_intent_maturity']['blocking_if_missing']
    missing_critical=[x for x in critical if not coverage.get(x)]
    status=_dimension_status(score,'project_intent_maturity',bool(missing_critical))
    findings=[]
    for key in missing_critical:
        findings.append(finding('PIM_CRITICAL_GAP','P1',f'Critical project-intent field is not evidenced: {key}.',category='project_intent',remediation=f'Define {key} before production execution.'))
    for key,present in coverage.items():
        if not present and key not in missing_critical:
            findings.append(finding('PIM_UNRESOLVED_FIELD','P2',f'Project-intent field is not evidenced: {key}.',category='project_intent',remediation=f'Define or explicitly mark {key} as not applicable.'))
    questions=[]
    qmap={
      'objective':'What problem or outcome must this system produce?',
      'audience_context':'Who or what context is the system serving?',
      'deliverable':'What exact deliverable or observable result is expected?',
      'constraints':'Which constraints, limits, or forbidden behaviors apply?',
      'inputs_evidence':'What inputs and evidence are authoritative?',
      'non_goals':'What is explicitly out of scope?',
      'decision_criteria':'How are competing choices resolved?',
      'acceptance_validation':'What proves the result is acceptable?',
      'failure_cases':'What failures must be detected or recovered from?',
      'delivery_contract':'What constitutes a complete, valid delivery?'
    }
    for k,v in coverage.items():
        if not v: questions.append(qmap[k])
    return {'score':score,'level':level,'status':status,'coverage':coverage,'missing_critical':missing_critical,'discovery_questions':questions,'project_brief_supplied':bool(project_brief_text),'findings':findings}

def _load_context_routing(target: Path):
    path=target/'config'/'context-routing.json'
    empty={'always_active':[],'on_demand':[],'historical':[],'excluded':[]}
    if not path.exists(): return empty
    try: obj=json.loads(path.read_text(encoding='utf-8'))
    except Exception: return empty
    return {k:list(obj.get(k,[])) for k in empty}

def _route_context_path(path, routing):
    for cls,key in [('EXCLUDED','excluded'),('HISTORICAL','historical'),('ON_DEMAND','on_demand'),('ALWAYS_ACTIVE','always_active')]:
        if _dep_match(path,routing[key]): return cls
    return 'UNCLASSIFIED'

def context_efficiency_audit(target,files,texts,lint,dag):
    routing=_load_context_routing(target)
    has_routing=any(routing.values())
    natural={'.md','.txt','.json','.yaml','.yml','.toml'}
    active_paths=[]; routed_counts=Counter()
    for f in files:
        cls=_route_context_path(f['path'],routing) if has_routing else 'UNCLASSIFIED'
        routed_counts[cls]+=1
        if f.get('extension') not in natural: continue
        if has_routing:
            if cls=='ALWAYS_ACTIVE': active_paths.append(f['path'])
            elif cls=='UNCLASSIFIED' and f.get('prompt_like'): active_paths.append(f['path'])
        elif f.get('prompt_like'):
            active_paths.append(f['path'])
    significant=[]
    for path in active_paths:
        text=texts.get(path,'')
        for line in text.splitlines():
            n=re.sub(r'\s+',' ',line.strip().lower())
            if len(n)>=40 and not n.startswith(('http://','https://')):
                significant.append(n)
    total=len(significant); unique=len(set(significant))
    redundancy=round((1-unique/max(total,1)),4) if total else 0.0
    active_set=set(active_paths)
    ambiguity=sum(1 for f in lint if f['rule'] in {'AMBIGUOUS_DIRECTIVE','AMBIGUITY_DENSITY'} and (not f.get('path') or f.get('path') in active_set))
    large=sum(1 for f in lint if f['rule']=='LARGE_PROMPT_SURFACE' and (not f.get('path') or f.get('path') in active_set))
    missing=sum(1 for f in dag['findings'] if f['rule']=='MISSING_DEPENDENCY')
    duplicate=sum(1 for f in lint if f['rule']=='DUPLICATE_DIRECTIVE' and (not f.get('path') or f.get('path') in active_set))
    routing_penalty=0 if has_routing or len(active_paths)<=5 else 5
    penalty_points=min(45,redundancy*100*1.5)+min(20,ambiguity*3)+min(15,large*5)+min(20,missing*10)+min(10,duplicate*2)+routing_penalty
    score=round(max(0,100-penalty_points),1)
    status=_dimension_status(score,'context_efficiency',False)
    findings=[]
    if redundancy>=DEFAULTS['reliability_envelope']['context_efficiency']['high_redundancy_ratio']:
        findings.append(finding('CONTEXT_REDUNDANCY','P2',f'Active-context significant-line redundancy ratio is {redundancy:.1%}.',category='context_efficiency',remediation='Consolidate repeated active normative/context material or route it on demand.'))
    if large:
        findings.append(finding('CONTEXT_LARGE_SURFACE','P2',f'{large} large active prompt-like surfaces may dilute active context.',category='context_efficiency',remediation='Route context by phase and load only decision-relevant material.'))
    if not has_routing:
        if len(active_paths)>5:
            findings.append(candidate_finding('CONTEXT_ROUTING_MISSING','P3','Several instruction surfaces lack explicit routing.',category='context_efficiency',remediation='Review phase routing; a small self-contained skill needs no routing file.'))
    return {'score':score,'status':status,'routing_contract_present':has_routing,'routed_file_counts':dict(routed_counts),'active_context_files':len(active_paths),'significant_lines':total,'unique_significant_lines':unique,'redundancy_ratio':redundancy,'ambiguity_findings':ambiguity,'large_prompt_surfaces':large,'missing_dependencies':missing,'duplicate_directive_findings':duplicate,'findings':findings}

def authority_quality_audit(files,texts,base_authority):
    corpus=_combined_text(texts).lower()
    urls=[]
    for text in texts.values(): urls += re.findall(r'https?://[^\s)\]>"\']+',text)
    unique_urls=sorted(set(urls))
    surfaces=sum(1 for f in files if re.search(r'(source|authority|provenance|reference|evidence)',f['path'],re.I))
    controls={
      'source_registry': surfaces>0 or bool(re.search(r'\b(source registry|source ledger|evidence ledger|provenance)\b',corpus,re.I)),
      'precedence_policy': bool(re.search(r'\b(source precedence|authority order|authority hierarchy|precedence|higher authority)\b',corpus,re.I)),
      'freshness_policy': bool(re.search(r'\b(freshness|stale|volatile|current evidence|revalidate.*source|source.*current)\b',corpus,re.I)),
      'contradiction_resolution': bool(re.search(r'\b(contradiction|conflict resolution|resolve.*conflict|conflicting sources)\b',corpus,re.I)),
      'decision_traceability': bool(re.search(r'\b(traceability|traceable|decision.*evidence|evidence.*decision|decision ledger|claim.*source)\b',corpus,re.I)),
      'source_classification': bool(re.search(r'\b(primary source|official documentation|official docs|standard|specification|source class|authority class)\b',corpus,re.I)),
    }
    base=round(sum(controls.values())/len(controls)*100,1)
    severe=sum(1 for f in base_authority['findings'] if f['severity']=='P0')
    major=sum(1 for f in base_authority['findings'] if f['severity']=='P1')
    score=round(max(0,base-severe*35-major*15),1)
    status=_dimension_status(score,'authority_quality',severe>0)
    findings=[]
    for k,v in controls.items():
        if not v:
            findings.append(finding('AUTHORITY_CONTROL_MISSING','P2',f'Authority-quality control not evidenced: {k}.',category='authority_quality',remediation=f'Define a machine- or human-verifiable {k.replace("_"," ")} control.'))
    # Source volume is descriptive only and never directly raises the score.
    return {'score':score,'status':status,'raw_source_count':len(unique_urls),'source_surface_count':surfaces,'controls':controls,'authority_conflicts':len(base_authority['findings']),'volume_affects_score':False,'findings':findings}

def structural_reliability_audit(files,texts,sg,dag):
    paths=[f['path'].lower() for f in files]
    corpus=_combined_text(texts).lower()
    checks={
      'state_model': sg['stage_coverage_score']>=70,
      'transition_model': sg['loop_closure_score']>=70,
      'validator_present': any(re.search(r'(^|/)(validate|validator|preflight|qa)',p) for p in paths),
      'schema_contract': any('schema' in p and p.endswith('.json') for p in paths),
      'regression_surface': any('regression' in p or '/tests/' in '/'+p for p in paths),
      'dependency_integrity': len(dag['cycles'])==0 and not any(f['rule']=='MISSING_DEPENDENCY' for f in dag['findings']),
      'release_or_delivery_gate': bool(re.search(r'\b(release gate|delivery gate|delivery validation|ready to publish|release state)\b',corpus,re.I)),
      'integrity_manifest': any(re.search(r'(manifest|checksum|sha256)',p) for p in paths) or bool(re.search(r'\b(checksum|sha-?256|manifest)\b',corpus,re.I)),
    }
    score=round(sum(checks.values())/len(checks)*100,1)
    blocking=not checks['validator_present'] and not checks['state_model']
    status=_dimension_status(score,'structural_reliability',blocking)
    findings=[finding('STRUCTURAL_CONTROL_MISSING','P2',f'Structural reliability control not evidenced: {k}.',category='structural_reliability',remediation=f'Add an explicit, testable {k.replace("_"," ")} control.') for k,v in checks.items() if not v]
    return {'score':score,'status':status,'checks':checks,'findings':findings}

def testability_audit(files,texts):
    paths=[f['path'].lower() for f in files]; corpus=_combined_text(texts).lower()
    checks={
      'automated_tests': any('/tests/' in '/'+p or p.startswith('tests/') for p in paths),
      'validator': any(re.search(r'(^|/)(validate|validator|preflight|qa)',p) for p in paths),
      'regression_tests': any('regression' in p for p in paths),
      'schema_validation': any('schema' in p and p.endswith('.json') for p in paths),
      'expected_failure_language': bool(re.search(r'\b(expected failure|must fail|reject|blocked|blocking|invalid.*reject)\b',corpus,re.I)),
      'recovery_or_revalidation': bool(re.search(r'\b(revalidate|re-validation|retry|rollback|recovery|correct.*validate)\b',corpus,re.I)),
      'acceptance_criteria': bool(re.search(r'\b(acceptance criteria|validation criterion|pass criteria|definition of done|pass/fail)\b',corpus,re.I)),
    }
    score=round(sum(checks.values())/len(checks)*100,1)
    blocking=not checks['validator'] and not checks['automated_tests']
    status=_dimension_status(score,'testability',blocking)
    findings=[finding('TESTABILITY_GAP','P2',f'Testability control not evidenced: {k}.',category='testability',remediation=f'Add a falsifiable {k.replace("_"," ")} contract/test.') for k,v in checks.items() if not v]
    return {'score':score,'status':status,'checks':checks,'findings':findings}

def delivery_integrity_audit(files,texts,dag):
    paths=[f['path'].lower() for f in files]; corpus=_combined_text(texts).lower()
    checks={
      'delivery_contract': bool(re.search(r'\b(delivery|deliverable|release|publish|package)\b',corpus,re.I)),
      'manifest_or_checksum': any(re.search(r'(manifest|checksum|sha256)',p) for p in paths) or bool(re.search(r'\b(checksum|sha-?256|manifest)\b',corpus,re.I)),
      'delivery_validation': bool(re.search(r'\b(delivery validation|validate.*delivery|release validation|release gate|delivery gate)\b',corpus,re.I)),
      'version_or_status': bool(re.search(r'\b(version|release state|status|ready|candidate)\b',corpus,re.I)),
      'dependency_clean': len(dag['cycles'])==0 and not any(f['rule']=='MISSING_DEPENDENCY' for f in dag['findings']),
      'stale_or_invalidation_policy': bool(re.search(r'\b(stale|invalidate|invalidation|downstream|dependency.*change)\b',corpus,re.I)),
      'atomic_or_complete_package': bool(re.search(r'\b(atomic|complete package|complete delivery|package manifest|all artifacts)\b',corpus,re.I)),
      'fingerprint_or_hash_lineage': bool(re.search(r'\b(fingerprint|hash|sha-?256|lineage)\b',corpus,re.I)),
    }
    score=round(sum(checks.values())/len(checks)*100,1)
    blocking=not checks['delivery_contract'] and not checks['delivery_validation']
    status=_dimension_status(score,'delivery_integrity',blocking)
    findings=[finding('DELIVERY_INTEGRITY_GAP','P2',f'Delivery-integrity control not evidenced: {k}.',category='delivery_integrity',remediation=f'Define and validate {k.replace("_"," ")}.') for k,v in checks.items() if not v]
    return {'score':score,'status':status,'checks':checks,'findings':findings}

def _core_status(score,key):
    threshold=DEFAULTS['reliability_envelope']['core_methodologies'][key+'_pass_score']
    return 'PASS' if score>=threshold else ('CONDITIONAL' if score>=50 else 'BLOCKING')

def reliability_profile(pim,ce,aq,sr,seml,msh,testability,delivery,findings,regression_status):
    dims={
      'project_intent_maturity':{'score':pim['score'],'status':pim['status'],'level':pim['level']},
      'context_efficiency':{'score':ce['score'],'status':ce['status']},
      'authority_quality':{'score':aq['score'],'status':aq['status'],'raw_source_count':aq['raw_source_count']},
      'structural_reliability':{'score':sr['score'],'status':sr['status']},
      'seml':{'score':seml,'status':_core_status(seml,'seml')},
      'msh':{'score':msh,'status':_core_status(msh,'msh')},
      'testability':{'score':testability['score'],'status':testability['status']},
      'delivery_integrity':{'score':delivery['score'],'status':delivery['status']},
    }
    weights=DEFAULTS['profile_weights']
    diagnostic=round(sum(dims[k]['score']*weights[k] for k in weights),1)
    execution_blockers=[k for k,v in dims.items() if v['status']=='BLOCKING']
    release_blockers=execution_blockers.copy()
    if regression_status=='FAIL': release_blockers.append('regression')
    sev=severity_counts(findings)
    for rank in ('P0','P1'):
        if sev[rank]: release_blockers.append('unresolved_'+rank.lower())
    execution={'status':'BLOCKED' if execution_blockers else ('CONDITIONAL' if any(v['status']=='CONDITIONAL' for v in dims.values()) else 'READY'),'blockers':execution_blockers}
    release={'status':'BLOCKED' if release_blockers else 'CONDITIONAL','blockers':release_blockers,'pending':['runtime_evaluation','platform_review']}
    if execution['status']=='BLOCKED' or release['status']=='BLOCKED': overall_status='BLOCKED'
    elif execution['status']=='CONDITIONAL' or release['status']=='CONDITIONAL': overall_status='CONDITIONAL'
    else: overall_status='PASS'
    return {'diagnostic_composite':diagnostic,'non_compensatory':True,'dimensions':dims,'execution_readiness':execution,'release_readiness':release,'overall_status':overall_status}

def severity_counts(findings):
    c=Counter(f['severity'] for f in findings if f.get('status','OPEN')=='OPEN')
    return {s:c.get(s,0) for s in ['P0','P1','P2','P3']}

def penalty(findings,defaults=DEFAULTS):
    c=severity_counts(findings)
    return sum(c[s]*defaults['severity_penalties'][s] for s in c)

def seml_score(graph):
    # 60% stage coverage, 40% transition closure, then severity penalty from SEML findings
    base=.60*graph['stage_coverage_score']+.40*graph['loop_closure_score']
    return round(max(0,base-penalty(graph['findings'])*0.35),1)

def msh_score(lint,authority,factors,variation,dag):
    groups={
      'prompt_engineering': lint,
      'authority': authority['findings'],
      'phase_consolidation': [f for f in lint if f['rule'] in {'LARGE_PROMPT_SURFACE','DUPLICATE_DIRECTIVE'}],
      'factor_optimization': factors['findings']+[f for f in lint if f['category']=='factor_optimization'],
      'variation_control': variation['findings']+[f for f in lint if f['rule']=='AMBIGUOUS_DIRECTIVE'],
      'regression': [],
      'dependency_orchestration': dag['findings'],
      'continuous_delivery': [f for f in lint if f['category']=='continuous_delivery'],
    }
    scores={}
    weights=DEFAULTS['msh_domains']
    for domain,fs in groups.items():
        scores[domain]=round(max(0,100-penalty(fs)),1)
    total=sum(scores[k]*weights[k] for k in weights)
    return round(total,1),scores

def remediation_plan(findings, phase):
    prio={'P0':0,'P1':1,'P2':2,'P3':3}
    items=[]
    seen=set()
    for idx,f in enumerate(sorted(findings,key=lambda x:(prio.get(x['severity'],9),x['rule'])),1):
        key=(f['rule'],f.get('path'),f.get('message'))
        if key in seen: continue
        seen.add(key)
        items.append({'id':f'{phase.upper()}-{idx:03d}','severity':f['severity'],'rule':f['rule'],'source':f.get('path'),'action':f.get('remediation') or 'Review and remediate the finding.','validation_criterion':f"Finding {f['rule']} no longer appears and no higher-severity regression is introduced.",'status':'PROPOSED'})
    return items

def gate(overall,seml,msh,findings,regression_status):
    c=severity_counts(findings); cfg=DEFAULTS['release_gate']
    reasons=[]
    if cfg['block_on_p0'] and c['P0']>0: reasons.append('unresolved P0')
    if c['P1']>cfg['max_unresolved_p1_for_pass']: reasons.append('unresolved P1')
    if overall<cfg['minimum_overall_score']: reasons.append('overall score below threshold')
    if seml<cfg['minimum_seml_score']: reasons.append('SEML score below threshold')
    if msh<cfg['minimum_msh_score']: reasons.append('MSH score below threshold')
    if regression_status=='FAIL': reasons.append('regression failed')
    return {'status':'PASS' if not reasons else ('FAIL' if c['P0'] or regression_status=='FAIL' else 'CONDITIONAL'),'reasons':reasons}

def compare_findings(before,after):
    def sig(f): return (f['rule'],f.get('path'),f.get('message'),f['severity'])
    b={sig(f):f for f in before}; a={sig(f):f for f in after}
    resolved=[b[k] for k in b.keys()-a.keys()]
    introduced=[a[k] for k in a.keys()-b.keys()]
    same=[a[k] for k in a.keys()&b.keys()]
    severe_new=[f for f in introduced if f['severity'] in {'P0','P1'}]
    status='PASS' if not severe_new else 'FAIL'
    return {'status':status,'resolved_count':len(resolved),'introduced_count':len(introduced),'unchanged_count':len(same),'new_high_severity':severe_new}


EXECUTION_MODES = tuple(DEFAULTS.get('execution_modes', {}).get('modes', {}).keys()) or ('audit-only','audit-and-propose','audit-and-remediate')

def execution_policy(mode):
    if mode not in EXECUTION_MODES:
        raise ValueError(f"invalid execution mode: {mode}")
    policy=dict(DEFAULTS['execution_modes']['modes'][mode])
    policy['mode']=mode
    return policy

def remediation_artifact(findings, phase, mode, post_target_provided=False):
    policy=execution_policy(mode)
    if mode=='audit-only':
        return {
          'mode':mode,'status':'SKIPPED_BY_MODE','mutation_permitted':False,
          'plan_generated':False,'items':[],
          'reason':'audit-only does not create an executable remediation sequence.'
        }
    items=remediation_plan(findings,phase)
    for item in items:
        item['execution_status']='NOT_EXECUTED'
        item['mutation_authorized']=bool(policy['mutation_permitted'])
    if mode=='audit-and-propose':
        status='PROPOSED'
    else:
        status='POST_TARGET_SUPPLIED' if post_target_provided else 'READY_FOR_EXECUTION'
    return {
      'mode':mode,'status':status,'mutation_permitted':bool(policy['mutation_permitted']),
      'plan_generated':True,'items':items
    }

def public_sanitize(final_benchmark, public_label=None):
    d=final_benchmark; inv=d['metrics']['inventory']
    label=('system-'+hashlib.sha256(d['fingerprint'].encode()).hexdigest()[:8])
    size_bucket='<10k' if inv['approx_tokens']<10000 else ('10k-50k' if inv['approx_tokens']<50000 else ('50k-200k' if inv['approx_tokens']<200000 else '200k+'))
    file_bucket='1-10' if inv['file_count']<=10 else ('11-50' if inv['file_count']<=50 else ('51-200' if inv['file_count']<=200 else '200+') )
    src=d['metrics'].get('raw_source_count',0); source_bucket='0' if src==0 else ('1-10' if src<=10 else ('11-50' if src<=50 else '50+'))
    dims={k:{'score':v['score'],'status':v['status']} for k,v in d['reliability_profile']['dimensions'].items()}
    return {
      'execution_mode':d['execution']['mode'],'public_label':label,
      'reliability':{'diagnostic_composite':d['reliability_profile']['diagnostic_composite'],'non_compensatory':True,'overall_status':d['reliability_profile']['overall_status'],'execution_readiness':d['reliability_profile']['execution_readiness']['status'],'release_readiness':d['reliability_profile']['release_readiness']['status'],'dimensions':dims},
      'scores':{'overall':d['scores'].get('overall',d['scores'].get('legacy_overall')),'seml':d['scores']['seml'],'msh':d['scores']['msh']},'release_gate':d['release_gate']['status'],'severity_counts':d['severity_counts'],'regression_status':d['regression']['status'],
      'structure':{'file_count_bucket':file_bucket,'dependency_nodes':d['metrics']['dependency_nodes'],'dependency_edges':d['metrics']['dependency_edges'],'authority_classes':d['metrics']['authority_classes']},
      'authority':{'raw_source_count_bucket':source_bucket,'source_volume_is_quality_score':False},
      'consumption':{'approx_token_bucket':size_bucket,'directive_density_per_1000_words':inv['directive_density_per_1000_words']},
      'timing':{'scan_seconds':d['metrics']['scan_seconds']},'generalized_themes':d['generalized_themes']
    }

def validate_public_payload(obj):
    forbidden={'path','excerpt','content','prompt','filename','file_name','sha256','target_fingerprint','secret','api_key','token'}
    violations=[]
    if any(not re.fullmatch(r'[a-z ]{1,64}',str(x)) for x in obj.get('generalized_themes',[])):
        violations.append('unexpected public theme')
    if not re.fullmatch(r'system-[0-9a-f]{8}',str(obj.get('public_label',''))): violations.append('public_label')
    def walk(x,p='root'):
        if isinstance(x,dict):
            for k,v in x.items():
                if k.lower() in forbidden: violations.append(p+'.'+k)
                walk(v,p+'.'+k)
        elif isinstance(x,list):
            for i,v in enumerate(x): walk(v,f'{p}[{i}]')
        elif isinstance(x,str):
            if re.search(r'\bsk-[A-Za-z0-9_-]{12,}\b',x): violations.append(p+'<secret-like>')
            if re.search(r'(^|\s)([A-Za-z]:\\|/home/|/Users/|/mnt/)',x): violations.append(p+'<path-like>')
    walk(obj)
    return violations

def artifact(name,data,execution_mode):
    if execution_mode not in EXECUTION_MODES:
        raise ValueError(f'invalid execution mode: {execution_mode}')
    return {'artifact_type':name,'schema_version':'1.2','execution_mode':execution_mode,'generated_at':now_iso(),'data':data}


def public_markdown(public):
    pub=['# Public Reliability Benchmark','',f"- Execution mode: **{public['execution_mode']}**",f"- Public label: **{public['public_label']}**",f"- Reliability status: **{public['reliability']['overall_status']}**",f"- Diagnostic composite: **{public['reliability']['diagnostic_composite']}**",'', '## Reliability dimensions','']
    for k,v in public['reliability']['dimensions'].items(): pub.append(f"- {k}: {v['score']} / {v['status']}")
    pub += ['', '## Structure','',f"- File count bucket: {public['structure']['file_count_bucket']}",f"- Dependency nodes: {public['structure']['dependency_nodes']}",f"- Dependency edges: {public['structure']['dependency_edges']}",f"- Raw source-count bucket: {public['authority']['raw_source_count_bucket']}",'','## Generalized themes','']+[f'- {x}' for x in public['generalized_themes']]
    return '\n'.join(pub)+'\n'
