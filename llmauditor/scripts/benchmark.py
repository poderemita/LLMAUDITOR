import argparse,json
from pathlib import Path
from run_audit import analyze
from auditor_core import reliability_profile,severity_counts
ap=argparse.ArgumentParser(); ap.add_argument('target'); args=ap.parse_args()
a=analyze(Path(args.target)); p=reliability_profile(a['pim'],a['context_efficiency'],a['authority_quality'],a['structural_reliability'],a['seml_score'],a['msh_score'],a['testability'],a['delivery_integrity'],a['findings'],'PENDING')
print(json.dumps({'reliability_profile':p,'severity_counts':severity_counts(a['findings'])},indent=2,ensure_ascii=False))
