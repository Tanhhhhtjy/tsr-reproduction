"""Each flag is a one-coordinate indistinguishability witness, never an edited training example."""
import sys,os,json,collections
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'src'))
from replay import frozen,pins,get,sha,write,payload,A,select_first_distinct_pair,remove_invalid_candidates
def d1(y):
 k=f'data/iter{y}/{y}_'
 c=json.loads(frozen(k+'chosen_judgement.json'));p=c if not y else json.loads(frozen(k+'rejected_judgement.json'))
 t=frozen(f'data/iter{y}/D1/train.json')
 buf=bytearray();matches=[]
 for x,r in zip(c,p):
  assert x['prompt']==r['prompt']
  z=select_first_distinct_pair(remove_invalid_candidates(x),remove_invalid_candidates(r),None,max_chosen_characters=2500)
  matches.append(z['valid'])
  if z['valid']:buf.extend(payload(x['prompt'],z['chosen']['text'],z['rejected']['text']))
 assert t==buf and len(matches)==5000
 return matches,sha(buf)
def output(c,p,f):
 # Independently choose scores, then sources, only then resolve the first feasible pair.
 high=max((u[1]for u in f+c),default=-1)
 low=min((u[1]for u in c+p),default=6)
 if high<=low:return None
 hs=f if any(u[1]==high for u in f)else c
 ls=c if any(u[1]==low for u in c)else p
 for _,q,l,k in hs:
  if q==high and l<=2500:
   for _,t,_,j in ls:
    if t==low and k!=j:return (k,j)
 return None
def pair(c,p,f):
 return (output(c,p,[]),output(c,p,f))
def analyze(y,proof,accepted):
 rows=[]
 for ok,(c,r,f,met,choice,queries)in zip(accepted,proof):
  if y==0:assert c==r
  src={'current':c,'past':r,'future':f}
  orig=pair(c,r,f)
  assert (orig[0]!=None)==ok and (orig[1]!=None)==bool(choice)
  ix={'Mi':c,'M0':r,'Mf':f}
  if choice:
   assert tuple(next(z[3]for z in ix[k]if z[0]==q)for k,q in choice)==orig[1]
  out={}
  for arm,bank in src.items():
   if arm=='past' and not y:continue
   state=[[0,0]for _ in range(3)]
   for pos,(j,s,l,g)in enumerate(bank):
    for ix1,b in enumerate((0,5,None)):
     if b==s:continue
     new=bank[:pos]+([[j,b,l,g]]if b!=None else [])+bank[pos+1:]
     h=new if arm=='current'else c
     p=h if not y else new if arm=='past'else r
     t=new if arm=='future'else f
     altered=pair(h,p,t)
     for ix2 in range(2):
      if altered[ix2]!=orig[ix2]:
       state[ix1][ix2]|=1<<j
       if arm=='future':
        assert ix2==1 and all(j in v[0]for v in queries.values())
   out[arm]=state
  rows.append(out)
 return rows
def sumup(rows):
 out={}
 for role in rows[0]:
  sets=collections.defaultdict(set)
  for i,row in enumerate(rows):
   for alt,flags in zip(('zero','five','invalid'),row[role]):
    for stage,w in enumerate(flags):
     for j in range(7):
      if w>>j&1:
       for k in (alt,'D%d'%(stage+1),'either'):
        sets[k].add((i,j))
  b=sets['either']
  out[role]=dict(invalid_only=len(b-sets['zero']-sets['five']),endpoints=len(sets['zero']|sets['five']),both=len(sets['D1']&sets['D2']),
   **{k:len(sets[k])for k in ['zero','five','invalid','D1','D2','either']})
 return out
def calculate(y,old):
 ok,h=d1(y)
 p=R/f'checks/iter{y}.json';assert sha(p.read_bytes())==old['proof']
 rows=analyze(y,json.loads(p.read_bytes()),ok)
 return dict(n=len(rows),d1_retained=sum(ok),d1_sha=h,d2_sha=old['original'],evidence=write(f'checks/necessary-{y}.json',rows),lower=sumup(rows))
def run():
 old=json.loads((R/'results.json').read_bytes())
 aa=[calculate(y,v)for y,v in enumerate(old['stages'])]
 low=sum(k['either']for x in aa for k in x['lower'].values())
 physical=old['arms']['lazy']['all_judgments_if_fixed_bank']
 assert 0<=low<=physical<=175000
 total=dict(total=175000,known_necessary=low,known_sufficient=physical,max_further_removable=physical-low,unused_by_lazy=175000-physical,at_least_fraction_of_possible_savings=(175000-physical)/(175000-low))
 x=dict(verified=True,summary=total,rounds=aa,inputs=pins,
   code=sha(Path(__file__).read_bytes()),spec=sha((A/'BOUND.md').read_bytes()),scope='exact per-row text and retention under the black-box score rule; lower bound via normalized identity')
 print(write('checks/necessity.json',x),total)
 for a in aa:print(a['d1_retained'],a['lower'])
if __name__=='__main__':run()
