"""Two fixed coordinates on the exact 40-topic four-cell comparison already defined."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from archives import *
import numpy as np
from fractions import Fraction as Q
D=E/'dream-history-read-20261216';L=E/'dream-origin-20261227';U=E/'dream-supply-20261216'
orig.update({D:'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28',
 L:'a2a8b0606a681e8fb595d592ef9deb33d8a5159f4bdfa6c7acb5a6d09b497f6d',
 U:'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108'})
bind(A/'TRANSFER.md','717ad5bed1f6e4d1cf6bef42b0c2b69896bc17725cd9a7a2909786c34aa6d3c6')
rows=frozen(L,'checks/topic.json')['t32'];tr=frozen(L,'checks/trace.json')
ids=sorted([i for i,z in rows.items()if 'gap'in z['values']],key=int)
assert len(ids)==40 and set(rows)==set(tr)
a=frozen(D,'inputs/layouts.json');M={r['id']:r for r in frozen(D,'raw/M1.json')['rows']};y=frozen(U,'rows.json')
def values(group,position):
 result={}
 for k,l,r in [('origin_yes','HY','BY'),('origin_no','HN','BN'),('quality_H','HY','HN'),('quality_B','BY','BN')]:
  cross=[v[position]-w[position]for v,w in itertools.product(group[l],group[r])]
  diff=[(1 if v>0 else 0 if v==0 else -1)for v in cross]
  result[k]=dict(exact=str(Q(sum(diff)+len(diff),2*len(diff))),n=len(diff),ties=diff.count(0))
 q={k:Q(v['exact']) for k,v in result.items()}
 s=(q['origin_yes']+q['origin_no'])/2;qual=(q['quality_H']+q['quality_B'])/2
 return dict(edges=result,per={k:str(v)for k,v in dict(**q,S=s,Q=qual,gap=s-qual).items()})
all0={};used=0
for i in ids:
 md=M[i];p=frozen(D,'raw/M1/'+i+'.npz',False);assert sumfile(p)==md['archive']
 byslot=collections.defaultdict(set)
 for role in 'BH':
  for r in y[i][role]:
   if r['score']==5 and r['reason']=='eligible':
    byslot[r['answer']].add(''.join(r['votes']))
 with np.load(p,allow_pickle=False)as f:v=f['log'][:,2].astype(float)
 pos=0;groups=collections.defaultdict(list);hashes=[]
 for g,claim in zip(a[i]['candidates'],md['answers'],strict=True):
  t=g['suffix'];key=g['answer'];rec=tr[i]['answers'][key]
  pos+=len(t)
  assert key==claim['answer']and len(t)==claim['n'] and t[-3:]==[128001,198,128001]and 128001 not in t[:-3]
  assert len(t)-8==rec['n'] and len(byslot[key])==1
  label,=byslot[key]
  if rec['used']or len(rec['author'])!=1 or label not in ('YY','NN')or rec['n']<32:continue
  groups[rec['author']+label[0]].append([float(v[pos-3]),float(v[pos-1])]);hashes.append(key);used+=1
 assert pos==len(v) and len(hashes)==len(set(hashes))and len(groups)==4
 out={k:values(groups,m)for m,k in enumerate(['first','extra'])}
 item=rows[i]['counts']
 for k0,k1 in [('origin_yes','S_yes'),('origin_no','S_no'),('quality_H','Q_H'),('quality_B','Q_B')]:
  assert out['extra']['edges'][k0]['n']==item[k1]['n']
 all0[i]=dict(hashes=hashes,**out)
idx=np.random.default_rng(20261227).integers(0,len(ids),(20000,len(ids)))
out={}
for key in ['S','Q','gap','origin_yes','origin_no','quality_H','quality_B']:
 out[key]={}
 first,extra=[[Q(all0[i][col]['per'][key])for i in ids]for col in ('first','extra')]
 for col,v in [('first',first),('extra',extra),('extra_minus_first',[x-y for x,y in zip(extra,first)])]:
  m=sum(v,Q(0))/len(v)
  z=np.asarray(list(map(float,v)))[idx].mean(1)
  out[key][col]=dict(n=len(v),mean=float(m),exact=str(m),ci=np.quantile(z,[.025,.975]).tolist())
print(put('checks/contrast.json',dict(n=len(ids),answers=used,origin=put('checks/contrast-origin.json',pins),raw=put('checks/contrast-rows.json',all0),
  statistics=out,script=sumfile(Path(__file__)))))
for k in ['S','Q','gap']:print(k,[(kk, round(z['mean'],4),[round(c,4)for c in z['ci']])for kk,z in out[k].items()])
