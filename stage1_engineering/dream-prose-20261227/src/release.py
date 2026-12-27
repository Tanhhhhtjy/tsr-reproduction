import hashlib,os,time,sys,json,re,datetime
from pathlib import Path
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
def digest(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest')else hashlib.sha256(f.read()).hexdigest()
def obj(k):return json.loads((R/k).read_bytes())
def write(k,data):
 p=R/k
 if p.exists():assert obj(k)==data;return
 assert not (R/'SHA256SUMS').exists()
 with p.open('xb')as f:f.write((json.dumps(data,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n').encode())
def main():
 s=obj('summary.json');a=obj('checks/independent.json');verify='--verify'in sys.argv
 proc=obj('freeze.json')
 assert proc['sha256']==s['protocol']==digest(R/'protocol.json')==a['protocol']
 assert a['verified']and a['decision']==s['decision']
 assert obj('checks/prose-end.json')['finished']=='F'
 log=next((R/'logs').glob('*.jsonl'))
 rows=[json.loads(k)for k in log.read_bytes().splitlines()]
 assert len(rows)==len(set((k['stage'],k.get('batch'))for k in rows))and rows[-1]['stage']=='sealed-prose'
 assert all(j['wall']>i['wall']for i,j in zip(rows,rows[1:]))
 assert obj('progress.json')['stage']=='sealed-prose'
 for k in obj('protocol.json')['bindings']:assert digest(R/k)==obj('protocol.json')['bindings'][k]
 cpu=s['resources'];z=obj('checks/prose-end.json')['runtime']
 write('resource-ledger.json',dict(**cpu,protocol=s['protocol'],started=z['start'],cpu_cores=z['cores'],command='../judge-stage1-20261119/rebuild/env/bin/python -IBu src/run.py prose',terminal=s['decision'],first_positions=a['current'],old_read=512,physical_forward_positions=1040,gpu_seconds=0,training=0,external=0,new_answers=0,reviewers=0,log=digest(log),free_estimate='MemAvailable from /proc/meminfo'))
 n=0
 for p in [*A.glob('*.md'),*R.glob('*.md')]:
  for link in re.findall(r'\]\(([^)]+)\)',p.read_text()):
   if not link.startswith('http'):
    assert (p.parent/link.split('#')[0]).exists(),(p,link)
    n+=1
 assert n>5
 paths=sorted([p for p in [*A.rglob('*'),*R.rglob('*')]if p.is_file()and not p.is_relative_to(R/'work') and p.name!='SHA256SUMS'])
 listing=''.join(digest(p)+'  '+os.path.relpath(p,R)+'\n'for p in paths);output=R/'SHA256SUMS'
 if verify or output.exists():assert output.read_text()==listing
 else:
  with output.open('x')as f:f.write(listing)
 print('verified',len(paths),'files',n,'links',digest(output))
if __name__=='__main__':main()
