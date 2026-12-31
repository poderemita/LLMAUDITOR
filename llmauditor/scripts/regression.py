import argparse,json
from pathlib import Path
from run_audit import analyze
from auditor_core import compare_findings
ap=argparse.ArgumentParser(); ap.add_argument('before'); ap.add_argument('after'); args=ap.parse_args()
b=analyze(Path(args.before)); a=analyze(Path(args.after))
r=compare_findings(b['findings'],a['findings']); r['score_delta']={'overall':round(a['overall']-b['overall'],1),'seml':round(a['seml_score']-b['seml_score'],1),'msh':round(a['msh_score']-b['msh_score'],1)}
print(json.dumps(r,indent=2,ensure_ascii=False))
