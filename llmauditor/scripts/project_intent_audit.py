from pathlib import Path
import argparse,json
from auditor_core import *
ap=argparse.ArgumentParser(description='Project Intent Maturity audit'); ap.add_argument('target'); args=ap.parse_args()
target=Path(args.target); inv,texts=inventory(target); files=inv['files']
print(json.dumps(project_intent_maturity(files,texts),indent=2,ensure_ascii=False))
