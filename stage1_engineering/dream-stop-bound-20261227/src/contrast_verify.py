"""Rebuild case membership from slot metadata and calculate by ranks, not pair enumeration."""
import os,sys,json,hashlib,math
from pathlib import Path
from collections import defaultdict
import numpy as np
from scipy.stats import rankdata
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
os.nice(12);os.umask(0o077)
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
j=lambda p:json.loads((R/p).read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
D=E/'dream-history-read-20261216';z=j('checks/contrast.json')
assert sha(R/'src/contrast.py')==z['script']and sha(R/'checks/contrast-origin.json')==z['origin']
for p,h in j('checks/contrast-origin.json').items():assert sha(P/p)==h
def verify(p):
 assert sha(D/'SHA256SUMS')=='801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28'
 k={str(Path(t[66:])):t[:64]for t in (D/'SHA256SUMS').read_text().splitlines()}
 assert k[p]==sha(D/p);return j(D/p)
m=verify('inputs/mapping.json');n=verify('raw/M1.json')
a=j(E/'dream-supply-20261216/rows.json');out=j('checks/contrast-rows.json')
assert z['raw']==sha(R/'checks/contrast-rows.json')
target={};answers=0
for f in n['rows']:
 i=f['id'];t=m[i]
 if t['early_match']or t['cut']:continue
 slots=t['slots']
 used={s['answer']for s in slots if s['seen_negative']or s['seen_positive']}
 cells=defaultdict(set)
 offset=0;loc={}
 for r in f['answers']:
  h=r['answer'];offset+=r['n'];loc[h]=(offset-3,offset-1)
  k={v['a']for v in slots if v['answer']==h}
  if len(k)!=1 or h in used or r['n']<40:continue
  role=next(iter(k))
  lab={tuple(x['votes'])for x in a[i][role]if x['answer']==h and x['reason']=='eligible'and x['score']==5}
  if lab=={('Y','Y')}:cells[role+'Y'].add(h)
  if lab=={('N','N')}:cells[role+'N'].add(h)
 if len(cells)<4:continue
 found=set().union(*cells.values());answers+=len(found)
 assert found==set(out[i]['hashes'])
 path=D/'raw/M1'/(i+'.npz');assert sha(path)==f['archive']
 with np.load(path,allow_pickle=False)as fp:x=fp['log'].astype(float)
 assert len(x)==offset
 target[i]={}
 for pos,token in enumerate(('first','extra')):
  vals={r:[x[loc[y][pos],2]for y in w]for r,w in cells.items()}
  results={}
  for field,pair in zip(('origin_yes','origin_no','quality_H','quality_B'),('HYBY','HNBN','HYHN','BYBN')):
   a1,b=vals[pair[:2]],vals[pair[2:]]
   rank=rankdata(a1+b,method='average')
   results[field]=(rank[:len(a1)].sum()-len(a1)*(len(a1)+1)/2)/(len(a1)*len(b))
  results['Q']=(results['quality_H']+results['quality_B'])*.5
  results['S']=(results['origin_yes']+results['origin_no'])*.5
  results['gap']=results['S']-results['Q']
  for name,v in results.items():
   from fractions import Fraction
   assert abs(v-float(Fraction(out[i][token]['per'][name])))<1.e-14
  target[i][token]=results
assert len(target)==z['n']==40 and answers==z['answers']==437 and target.keys()==out.keys()
err=0
for k,vs in z['statistics'].items():
 for tag,metric in vs.items():
  ary=np.array([target[i][tag][k]if tag!='extra_minus_first'else target[i]['extra'][k]-target[i]['first'][k]for i in sorted(target,key=int)])
  rnd=np.random.Generator(np.random.PCG64(20261227))
  boot=np.sort(np.hstack([rnd.choice(ary,(500,40)).mean(axis=1) for f in range(40)]))
  err=max(err,abs(ary.mean()-metric['mean']),np.max(abs(np.array(metric['ci'])-np.interp(np.array([.025,.975])*(len(boot)-1),np.arange(len(boot)),boot))))
assert err<1.e-12
rec=dict(verified=True,answers=answers,comparisons_aggregated=40*2*7,max_error=float(err),code=sha(Path(__file__)),table=sha(R/'checks/contrast.json'))
p=R/'checks/contrast-verified.json';raw=(json.dumps(rec,indent=1,sort_keys=True)+'\n').encode()
if p.exists():assert p.read_bytes()==raw
else:
 assert not (R/'SHA256SUMS').exists()
 with p.open('xb')as f:f.write(raw)
print(rec['comparisons_aggregated'],err)
