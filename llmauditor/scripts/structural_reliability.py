from pathlib import Path
import argparse,json
from auditor_core import *
ap=argparse.ArgumentParser(description='Structural Reliability audit'); ap.add_argument('target'); args=ap.parse_args()
target=Path(args.target); inv,texts=inventory(target); files=inv['files']
print(json.dumps(structural_reliability_audit(files,texts,state_graph(files,texts),dependency_dag(target,files,texts)),indent=2,ensure_ascii=False))
