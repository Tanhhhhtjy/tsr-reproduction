"""Print counts only. Do not read decisions or outcomes."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
d={}
for p in sorted((R/'checks').glob('*-pack.json')):
 key=p.stem[:-5];info=read(p)['seats']
 a={};done=0;left=[];n=0
 for k,y in info.items():
  path=R/'review'/k
  if (path/'receipt.json').exists():done+=1;n+=y['n'];continue
  if (path/'progress.json').exists():
   at=len(read(path/'progress.json'));a[k]=at;n+=at
  else:left.append(k)
 d[key]=dict(sealed=done,seats=len(info),partial=a,completed=n,total=sum(o['n'] for o in info.values()),unstarted=left)
 if len(sys.argv)==1 or key in sys.argv[1:]:
  print(key,str(n)+'/'+str(d[key]['total']),str(done)+'/'+str(len(info)),'active',a,'unstarted',*left)
if not (R/'summary.json').exists():
 x=dict(utc=utc(),counts=d,returned=sum(v['completed'] for v in d.values()),assigned=sum(v['total'] for v in d.values()))
 write(R/'review-progress.json',x,False)
 with (R/'logs/monitor.jsonl').open('a') as f:print(json.dumps(x),file=f)
 print(x['utc'],x['returned'],x['assigned'])
