import argparse,json
from pathlib import Path
from auditor_core import public_sanitize,validate_public_payload
ap=argparse.ArgumentParser(); ap.add_argument('final_benchmark_json'); ap.add_argument('--label'); args=ap.parse_args()
obj=json.loads(Path(args.final_benchmark_json).read_text(encoding='utf-8'))
final=obj.get('data',obj)
p=public_sanitize(final,args.label); v=validate_public_payload(p)
if v: raise SystemExit('Sanitization failed: '+', '.join(v))
print(json.dumps(p,indent=2,ensure_ascii=False))
