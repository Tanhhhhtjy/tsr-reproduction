"""Check if the legacy +0.3H has a plausible equal-norm local control. No model forward or text/quality selection."""
from pathlib import Path
import json,numpy as np,hashlib,sys,contextlib,math
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'src'))
from master_check import D,sha,b16,safepart,at,get
def compare(phase):
 arms=['M0','M1','Mf1']
 with contextlib.ExitStack() as ctx:
  sf={a:{i:safepart(D/a/f'model-{i:05d}-of-00004.safetensors',ctx) for i in range(1,5)} for a in arms}
  loc={key:(i,t) for i,(_,_,ix) in sf['M1'].items() for key,t in ix.items()}
  vals=[];slots=[]
  for p in get(R/'checks/master.json')['coordinates']:
   name=p['key'];i,t=loc[name];j=p['block'];n=p['n']
   if phase=='check':
    j=(j+1+int(sha(('offset|'+name).encode()),16)%1023)%1024
    assert j!=p['block']
   slots.append(j);slot=[]
   for k in arms:
    f,h,l=sf[k][i];assert t==l[name]
    block=at(f,h+t['data_offsets'][0]+2*n*j,2*n)
    slot.append((np.frombuffer(block,'<u2').astype('<u4')<<16).view('<f4'))
   vals.append(slot)
 a,b,c=np.concatenate(vals,axis=1)
 keep=(a!=b)|(b!=c);a,b,c=a[keep],b[keep],c[keep]
 h=b-a;u=c-b
 def norm(x):return float(np.linalg.norm(x.astype('d')))
 def alt(x,g):return b16(c+np.float32(x)*g)-c
 def stats(v,g):
  return dict(norm_rel_F1=norm(v)/norm(u),cos=float(v.astype('d')@g.astype('d'))/(norm(v)*norm(g)) if norm(v) else None,changes=int(np.count_nonzero(v)))
 target=alt(.30,h)
 def dist(e):return norm(alt(e,u))/norm(target)
 r=dict(sample=phase,hash_slots=sha(json.dumps(slots).encode()),n=sum(p['n'] for p in get(R/'checks/master.json')['coordinates']),hist03=stats(target,h),opposite_norm_ratio=norm(alt(-.30,h))/norm(target),direct03_norm_ratio=dist(.3))
 if phase=='fit':
  lo,hi=0.,1.
  for i in range(20):
   mid=(lo+hi)*.5
   if dist(mid)<1:lo=mid
   else:hi=mid
  selected=min([lo,hi],key=lambda x:abs(dist(x)-1))
  r['bracket']=[[x,dist(x)] for x in [lo,hi]]
 else:selected=fit['local_extra']
 r.update(local_extra=selected,norm_ratio=dist(selected),control=stats(alt(selected,u),u))
 return r
fit=compare('fit')
check=compare('check')
out=dict(exported_BF16_only=True,code=sha(Path(__file__).read_bytes()),method='Exploratory amplitude check for two extra moves from Mf1. Same 224 matrices, equal fraction, disjoint blocks. Baseline updates use exported weights. Binary bracketing for 20 steps on [0,1]. Fit uses no outputs or evaluators. Not full-model matching.',fit=fit,check=check)
p=R/'checks/amplitude.json'
if p.exists():assert get(p)==out
else:p.write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
print(out)

