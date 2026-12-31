from pathlib import Path
import argparse,json
from auditor_core import *
ap=argparse.ArgumentParser(description='Context Efficiency audit'); ap.add_argument('target'); args=ap.parse_args()
target=Path(args.target); inv,texts=inventory(target); files=inv['files']
print(json.dumps(context_efficiency_audit(target,files,texts,prompt_lint(files,texts),dependency_dag(target,files,texts)),indent=2,ensure_ascii=False))
