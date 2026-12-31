from pathlib import Path
import argparse, json
from auditor_core import *
ap=argparse.ArgumentParser(description='Run prompt lint'); ap.add_argument('target'); args=ap.parse_args()
target=Path(args.target); inv,texts=inventory(target); files=inv['files']
print(json.dumps(prompt_lint(files,texts),indent=2,ensure_ascii=False))
