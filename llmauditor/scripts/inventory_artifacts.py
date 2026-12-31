"""Read-only, all-format storage inventory. Findings never authorize deletion."""
from pathlib import Path
import argparse,collections,hashlib,json,os,re,stat
def inventory(root):
 root=Path(root).resolve(strict=True);entries=[];skipped=[]
 def linked(p):return p.is_symlink() or bool(getattr(p.stat(follow_symlinks=False),'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT)
 for folder,dirs,files in os.walk(root,followlinks=False):
  kept=[]
  for name in dirs:
   p=Path(folder)/name
   if linked(p):skipped.append(str(p.relative_to(root)))
   else:kept.append(name)
  dirs[:]=kept
  for name in sorted(files):
   p=Path(folder)/name
   if linked(p):skipped.append(str(p.relative_to(root)));continue
   h=hashlib.sha256()
   with p.open('rb') as stream:
    for block in iter(lambda:stream.read(1048576),b''):h.update(block)
   entries.append({'path':p.relative_to(root).as_posix(),'bytes':p.stat().st_size,'sha256':h.hexdigest(),'extension':p.suffix.lower()})
 groups=collections.defaultdict(list);sizes=collections.defaultdict(lambda:{'files':0,'bytes':0})
 for e in entries:groups[e['sha256']].append(e['path']);sizes[e['extension']]['files']+=1;sizes[e['extension']]['bytes']+=e['bytes']
 return {'files':len(entries),'bytes':sum(e['bytes'] for e in entries),'by_extension':dict(sizes),'entries':entries,'byte_duplicate_groups':[g for g in groups.values() if len(g)>1],'filename_review_candidates':[e['path'] for e in entries if re.search(r'(?:[-_ ](?:fixed|revised|corrected|final\d*|v\d+|corrigido|revisado|vers[aã]o\d+))(?=\.|[-_ ])',Path(e['path']).name,re.I)],'skipped_links':skipped,'deletion_authorized':False,'interpretation':'Confirm product/source/channel/specification roles, semantic differences and dependencies before classifying duplicates or revisions.'}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
 if a.output.resolve().is_relative_to(a.root.resolve()):raise ValueError('Output must be outside audited root')
 result=inventory(a.root);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(json.dumps({k:result[k] for k in ['files','bytes','deletion_authorized']}))
if __name__=='__main__':main()
