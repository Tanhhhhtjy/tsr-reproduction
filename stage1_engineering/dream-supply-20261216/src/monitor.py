from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
z=read(R/'checks/supply-pack.json');n=z['total'];meta=z['seats'];closed=set()
x={}
for seat in sorted(meta):
 d=R/'review'/seat
 if (d/'receipt.json').exists():closed.add(seat)
 x[seat]=len(read(d/'progress.json')) if (d/'progress.json').exists() else 0
p=dict(at=utc(),active={k:v for k,v in x.items() if v and k not in closed},done=sorted(closed),submitted=sum(x.values()),n=n,gpu_hours=0,training=0,api=0)
write(R/'progress.json',p,False)
with (R/'logs/progress.jsonl').open('a') as f:print(json.dumps(p),file=f)
print(sum(x.values()),n,'received',len(closed),'partial',p['active'],'not started',[k for k,v in x.items() if v==0])

