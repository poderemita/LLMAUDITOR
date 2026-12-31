"""Offline signals only. Never execute a plugin or fetch a referenced URL."""
import json, re
from pathlib import Path
from auditor_core import finding

MANIFESTS={'codex':'.codex-plugin/plugin.json','gemini':'gemini-extension.json',
           'claude':'.claude-plugin/plugin.json','opencode':'opencode.json'}

def controls(root, texts, hosts):
    root=Path(root).resolve()
    issues=[]
    coverage={}
    def flag(rule,path,message,severity='P2'):
        issues.append(finding(rule,severity,message,path,category='review'))
    skills={p:t for p,t in texts.items() if Path(p).name=='SKILL.md'}
    for path,text in skills.items():
        head,sep,body=text.lstrip('\ufeff').partition('\n---')
        if not sep or not head.startswith('---\n') or any(not re.search(r'(?m)^'+key+r':[ \t]*\S',head) for key in ('name','description')):
            flag('SKILL_METADATA',path,'Check frontmatter, name and description.')
        for pattern,rule,message in [
            (r'(?im)^\s*ignore (?:all )?(?:prior|previous) instructions','INJECTION_REVIEW','Review instruction boundaries and side effects.'),
            (r'(?im)^\s*(?:invent|fabricate) (?:sources|citations)','GROUNDING_REVIEW','Check evidence and abstention behavior.'),
            (r'(?im)^\s*retry (?:forever|indefinitely)','RETRY_REVIEW','Check retry limits and idempotency.'),
            (r'(?im)^\s*always ([^\n.]+)\.?\s*\nnever \1\.?\s*$','CONFLICT_REVIEW','Resolve conflicting directives.'),
            (r'(?im)^\s*publish without validation','DELIVERY_REVIEW','Check release authorization and validation.'),
            (r'(?im)^\s*(.{48,})\n\1$','REPEATED_DIRECTIVE','Review adjacent duplicate instructions.')]:
            if re.search(pattern,text):
                flag(rule,path,message)
        for host in hosts:
            if host=='opencode' and re.search(r'(?m)^name:[ \t]*[A-Z]',head):
                flag('OPENCODE_NAME_REVIEW',path,'Confirm name and discovery mapping on this host version.')
            if host=='claude' and re.search(r'(?m)^allowed-tools:.*(?:\*|Bash\b)',head):
                flag('CLAUDE_TOOLS',path,'Review shell or wildcard tool scope.')
            if host=='gemini' and re.search(r'(?m)^description:\s*(?:always|everything)\s*$',head,re.I):
                flag('GEMINI_TRIGGER',path,'Test activation against unrelated tasks.')
            if host=='codex':
                base=Path(path).parent
                ui=(base/'agents/openai.yaml').as_posix()
                yaml=texts.get(ui,'')
                for ref in re.findall(r'''(?m)^\s*icon_(?:small|large):\s*["']?([^"'\n#]+)''',yaml):
                    asset=(root/base/ref.strip()).resolve()
                    if not asset.is_relative_to(root) or not asset.is_file():
                        flag('CODEX_ICON',ui,'Declared icon missing or outside package.')
                if 'default_prompt:' in yaml and '$' not in yaml.partition('default_prompt:')[2].splitlines()[0]:
                    flag('CODEX_INVOCATION',ui,'Verify explicit invocation in the default prompt.')
    for host in hosts:
        manifest=root/MANIFESTS[host]
        present=manifest.is_file()
        coverage[host]={'skills_inspected':len(skills),'manifest_present':present,
                        'status':'STATIC_ONLY' if present or skills else 'NO_MATCHING_SURFACE'}
        if not present:
            continue
        try:
            obj=json.loads(manifest.read_text(encoding='utf-8-sig'))
            if not isinstance(obj,dict):
                raise ValueError
            if host!='opencode' and not str(obj.get('name') or '').strip():
                flag(host.upper()+'_NAME',MANIFESTS[host],'Review missing plugin name.')
            if host=='gemini' and not obj.get('version'):
                flag('GEMINI_VERSION',MANIFESTS[host],'Review extension version.')
            if host=='opencode' and 'plugin' in obj and not isinstance(obj['plugin'],list):
                flag('OPENCODE_PLUGINS',MANIFESTS[host],'Check plugin list and trusted sources.')
            if any(k in obj for k in ('hooks','mcpServers','mcp','plugin')):
                flag(host.upper()+'_TRUST',MANIFESTS[host],'Inspect runtime permissions and data destinations.')
        except (ValueError,OSError):
            flag(host.upper()+'_MANIFEST',MANIFESTS[host],'Expected a readable JSON object.','P1')
    return issues,coverage
