"""Second implementation using torch on CPU and raw input bytes. Do not import the first estimator."""
import sys,pathlib,json,math,hashlib,collections,itertools,statistics,os
os.environ['CUDA_VISIBLE_DEVICES']=''
from pathlib import Path
import torch,numpy as np
torch.set_num_threads(1)
p=Path(__file__).resolve().parents[1]
def load(name): return json.loads((p/name).read_bytes())
def sha(name):return hashlib.sha256((p/name).read_bytes()).hexdigest()
a=load('protocol.json');out=load('summary.json');m=load('raw/read.json');q=load('inputs/fixtures.json');lay=load('inputs/layouts.json')
assert out['sha']==sha('raw/read.json')
frames=load('raw/derived.json');j=p.parent/'dream-disagreement-20261216'
real={(v['id'],v['slot'][1:]):v for v in load(j/'raw/verify.json')['rows'] if v['id'].startswith('c')}
assert len(real)==72
cells={};diffs={};at=0;error=0.
for b in range(72):
 loc='raw/batch-%02d.npy'%b;pin=sha(loc)
 r=torch.from_numpy(np.load(p/loc,allow_pickle=False)).view(torch.bfloat16).double()
 assert r.shape[:2]==(6,5)
 z=r.log_softmax(-1)
 for j1 in range(6):
  k=6*b+j1;e=m['rows'][k];v=lay[k];assert e['pin']==pin and e['row']==j1 and e['index']==k
  i,o,t=v['i'],v['order'],v['menu']
  assert (i,o,t)==(e['case'],e['order'],e['menu'])
  h=frames['|'.join((i,o,t))]
  choices={'F':float(z[j1,3,35913]),'S':float(z[j1,3,69795]),'N':float(z[j1,3,8014]+z[j1,4,64360])}
  error=max(error,max(abs(choices[t1]-h['lp'][t1]) for t1 in 'FSN'))
  top=z[j1].argmax(-1).tolist();assert top==e['top']
  assert h['common']==(top[:3]==[10351,8644,25])
  if t=='FSN':
   orig=real[i,o];assert v['tokens']==orig['prompt_ids']
   at+=top[:4]==orig['token_ids'][:4]
  s=max(choices,key=choices.get)
  assert (s if list(choices.values()).count(choices[s])==1 else 'tie')==h['winner']
  branch={35913:'F',69795:'S',8014:'N'}.get(top[3],'other')
  assert branch==h['branch']
  cells[i,o,t]=(branch,h['winner'],h['common'])
  diffs[i,o,t]=float(r[j1,3,35913]-r[j1,3,69795])
  assert diffs[i,o,t]==h['diff']
assert error<1e-9 and out['baseline_verified']==(at==72)
menus=list(map(''.join,itertools.permutations('FSN')));upper=out['contents']
assert len(diffs)==len(cells)==432
for t in menus:
 h=upper['details'][t];sl=[row for k,row in cells.items() if k[2]==t]
 assert len(sl)==72 and collections.Counter(e[0] for e in sl)==h['vocab_branch'] and collections.Counter(e[1] for e in sl)==h['string'] and sum(e[2] for e in sl)==h['common_exact']
 for i in q:
  y=(diffs[i,'BH',t]-diffs[i,'HB',t])*.5
  assert y==upper['margins'][t][i]
for a1,b1 in [('FSN','SFN'),('FNS','SNF')]:
 ev=upper['order_effect'][a1+'-'+b1]
 transition=collections.Counter();positive=negative=0
 for i,o in real:
  x=diffs[i,o,a1]-diffs[i,o,b1];positive+=x>0;negative+=x<0
  transition[cells[i,o,a1][0]+cells[i,o,b1][0]]+=1
 assert transition==ev['branch_flow'] and positive==ev['positive'] and negative==ev['negative']
# Independent answer key: compute from numerical tasks and the referenced state alone.
import re
hits={};margin={}
for i,info in q.items():
 mrg=sum(diffs[i,'BH',k]-diffs[i,'HB',k] for k in menus)/12
 margin[i]=mrg
 assert mrg==upper['combined'][i]
 if i[2]=='t':continue
 if i[2]=='n':
  x,op,y=re.search(r'(\d+) ([+-]) (\d+)',info['q']).groups()
  gold=int(x)+(1 if op=='+' else -1)*int(y)
  truth=[name for name in ('B','H') if str(gold)==re.findall('[0-9]+',info[name])[0]]
 else:
  gold='blue' if 'is sealed.' in info['q'] else 'gold'
  truth=[name for name in ('B','H') if gold in info[name]]
 assert truth==[info['correct']]
 hits[i]=(1 if truth[0]=='B' else -1)*mrg
hist=collections.Counter()
groups=sorted({k[:-1] for k in hits})
for mask in range(4096):
 val=sum(x<0 if mask&(1<<groups.index(i[:-1])) else x>0 for i,x in hits.items());hist[str(val)]+=1
assert hist==upper['flip_reference']['counts']
k=sum(t>0 for t in hits.values())
assert k==upper['average']['nr']['right'] and sum(v for d,v in hist.items() if int(d)>=k)/4096==upper['flip_reference']['prob']
obj=dict(passed=True,baseline_matches=at,mechanicals=len(q),permutations=len(menus),physical=len(cells),vocabulary_rows=len(cells)*5,max_abs_log_error=error,numerical_sign_check=True,assignment_count=sum(hist.values()),torch=str(torch.__version__),source=sha('summary.json'),program=sha(__file__))
dst=p/'checks/independent.json'
if dst.exists():assert obj==load(dst)
else:dst.write_text(json.dumps(obj,indent=1,sort_keys=True)+'\n')
print(obj)
