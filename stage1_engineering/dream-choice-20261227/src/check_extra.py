"""Check quality accounting, numeric envelopes, exact direction ties and membership from scratch."""
import sys,os,math,json,hashlib,collections,itertools
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr,rankdata
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R/'src'))
from oldballots import check_old as voters,h,read
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
os.nice(12)
grades=voters()
z=read('checks/sensitivity.json');raw=read('checks/readouts.json')
assert z['on_raw']==h(R/'checks/readouts.json')and z['source']==h(R/'src/sensitivity.py')
assert z['decision']==h(R.parents[1]/'analysis'/R.name/'PRECISION.md')
e=R.parent/'dream-selection-limits-20261227'
assert h(e/'SHA256SUMS')==z['limits']
actions=read('checks/rows.json')
tallied=0
def truth(s,r):
 return [int(r['grade'][s]=='Y'),int(r['win'][s+'R']==s),int(r['win'][s+'R']=='R'),
   int(r['grade'][s]+r['grade']['R']=='YN'and r['win'][s+'R']==s),int(r['grade'][s]+r['grade']['R']=='NY'and r['win'][s+'R']=='R')]
def limits(v,n):
 # Independent reachable table for each exact number of swaps.
 avail={(0,0)}
 for d in v:avail|={(j+1,l+d)for j,l in avail if j<n}
 ok=[s for j,s in avail if j==n]
 return min(ok),max(ok)
for mode,block in z['usefulness'].items():
 chosen={i:r['metric'][mode]['actual']for i,r in actions.items()}
 for j,field in enumerate(['qualified','wins_R','loses_R','supported','opposite']):
  total=sum(truth(chosen[i],r)[j]for i,r in grades.items())
  pos=neg=0;lb=ub=base=sum(truth('B',r)[j]for r in grades.values())
  for st,tag in [('B','lost'),('H','gained'),('?','unknown')]:
   pop={i:truth('H',r)[j]-truth('B',r)[j]for i,r in grades.items()if r['win']['BH']==st}
   sub=[t for i,t in pop.items()if chosen[i]=='H'];n=len(sub);assert n==block[tag]
   lo,hi=limits(pop.values(),n)
   lb+=lo;ub+=hi;pos+=sub.count(1);neg+=sub.count(-1)
   if field!='wins_R':assert [sub.count(k)for k in (-1,0,1)]==block['cells'][tag][field]
  assert block['ledger'][field]==dict(number=total,before=base,plus=pos,minus=neg,matched_min=lb,matched_max=ub)
  tallied+=1
for kind,cell in z['absolute'].items():
 k=kind if len(kind)==1 else'R'
 slots=[(r['grade'][k],r['length'][k],raw[r['key'][k]])for r in grades.values()if len(kind)==1 or kind==r['origin']]
 obs=[e for e in slots if e[-1]['valid']]
 assert cell['n']==len(slots)and cell['valid']==len(obs)
 for label,fn in [('s','native'),('w','similarity')]:
  m=cell[fn]
  cand=[r[-1][label]for r in obs];lens=[r[1]for r in obs]
  if m['rho_characters']is not None:assert abs(m['rho_characters']-spearmanr(cand,lens).statistic)<1e-12
  a,b=([r[-1][label]for r in obs if r[0]==c]for c in 'YN')
  assert (len(a),len(b))==(m['positive'],m['negative'])
  n=len(a)
  if a and b:
   val=(sum(rankdata(a+b)[:n])-n*(n+1)/2)/(n*len(b))
   assert abs(val-m['auc'])<1e-12
  tallied+=1
ranks={}
for uid in raw:
 m=np.load(R/'raw/F'/(uid+'.npy'),allow_pickle=False)
 rows=[]
 for a in m:
  b=np.argmax(a);copy0=a.copy();copy0[b]=-np.inf
  rows.append(float(a[b])-float(np.max(copy0)))
 ranks[uid]=rows
for stress in z['consistency'].values():
 ep=stress['eps'];unambiguous=set()
 for uid,q in raw.items():
  if q['valid']and all((q[k]['Z']==1 or math.log(q[k]['Z']/(1.-q[k]['Z']))>=2*ep) and g>2*ep for k,g in zip(['pass_q','fail_q'],ranks[uid])):unambiguous.add(uid)
 assert len(unambiguous)==stress['coverage']['items'].get('readable',0)
 for field,fn in [('s','native'),('w','similarity')]:
  s=stress['methods'][fn];noise=s['max_gap_change']
  for relation,m in s['by_pair'].items():
   st=known=good=0
   for i,v in grades.items():
    a,b=[v['key'][x] for x in relation]
    if a in unambiguous and b in unambiguous and abs(raw[a][field]-raw[b][field])>noise:
     st+=1;known+=int(v['win'][relation]!='?')
     good+=int(v['win'][relation]==relation[int(raw[b][field]>raw[a][field])])
   assert (st,known,good)==(m['robust_decision'],m['known_and_robust'],m['stable_correct'])
   tallied+=1
for e,panels in z['matrix'].items():
 for name,m in panels.items():
  def include(r):
   gap=r['length'][e[0]]-r['length'][e[1]];w=r['win'][e]
   if name in ('M0','M1'):return name==r['origin']
   if name=='all':return True
   if name=='within_100':return abs(gap)<=100
   if name=='equal':return not gap
   if name=='unsettled':return w=='?'
   if name.endswith('_ok'):return ['neither_ok','one_ok','both_ok'].index(name)==sum(r['grade'][a]=='Y'for a in e)
   if w=='?':return False
   relative=gap if w==e[0]else -gap
   return {'long_wins':relative>0,'short_wins':relative<0,'equal_wins':relative==0}[name]
  group=[i for i,r in grades.items()if include(r)]
  assert len(group)==m['n'] and m['known']==sum(grades[i]['win'][e]!='?'for i in group)
  for fn in ('native','similarity'):
   pick={i:actions[i]['metric'][fn]['dec'][e]for i in group}
   assert m[fn]['correct']==sum(grades[i]['win'][e]==c for i,c in pick.items())
   assert m[fn]['longer']==sum(grades[i]['length'][c]>grades[i]['length'][e.replace(c,'')]for i,c in pick.items()if c in e)
   tallied+=1
answer=dict(verified=True,cells=tallied,readings=len(ranks),result=h(R/'checks/sensitivity.json'),source=h(Path(__file__)))
p=R/'checks/independent-sensitivity.json';a=(json.dumps(answer,sort_keys=True)+'\n').encode()
if p.exists():assert p.read_bytes()==a
else:
 assert not (R/'SHA256SUMS').exists()
 with p.open('xb')as f:f.write(a)
print(tallied)
