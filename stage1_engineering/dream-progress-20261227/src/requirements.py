"""Conditional decision boundary. No sampling, no change to a model or label."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
import json,hashlib,math,itertools,sys,os
assert sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')and __debug__
D=Path(__file__).resolve().parents[1];P=D.parent.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(p,h):
 assert sha(p)==h and p.resolve().is_relative_to(P)
 return p
doc=check(P/'analysis'/D.name/'REQUIREMENTS.md','2f6efa6568e7b5f13d93b3dfca951d02e014dac5fd69e155a2880dadc3549f31')
refs={'shortlist-20261227':'0b855a12b5f7b1578c3ff38bf10f1cb9f065491e7ead7c479afae6f8dca093dc','roles-20261222':'d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26','audit-value-20261227':'4ad2628757b2c246aa4ef733587c9ec4b4b350f773c5c94698d439d4db8b723b'}
files={}
def load(k,f):
 s=next(a for a in refs if a.startswith(k+'-'));e=D.parent/('dream-'+s)
 m=check(e/'SHA256SUMS',refs[s]);dig={str(Path(line[66:])):line[:64]for line in m.read_text().splitlines()}
 key=f+'.json';file=check(e/key,dig[key]);files[str(file.relative_to(P))]=sha(file)
 return json.loads(file.read_bytes())
S=load('shortlist','checks/order')['rows'];L=load('roles','checks/linked')
A=load('roles','checks/recovered');assert load('shortlist','checks/independent')['ok']
assert load('roles','checks/vote-audit')['verified']
def test(win,loss):
 return win>loss and 20*sum(math.comb(win+loss,i)for i in range(loss+1))<=2**(win+loss)
def tail(win,loss):return Fraction(sum(math.comb(win+loss,i)for i in range(loss+1)),2**(win+loss))
def primary(use):
 sizes=Counter();forced=Counter();base=[0]*4
 for k,t in S.items():
  j=L.get(k)
  if not j:continue
  m={j['ids'][w]:w for w in j['ids']}
  def grade(i):
   w=m[t['names'][i]]
   if j['d'][w]['single']!='Y'or j['d']['R']['single']!='N':return False
   votes=j['votes'].get(w+'>R')
   return bool(use)if not votes else all(v in [1,2]for v in votes)
  B,H=t['start'];label=2*int(grade(H))+int(grade(B))
  rest=[i for i in t['rank']['body'] if i not in [B,H]][:2]
  flags=[grade(i)for i in [B,H]+rest]
  sizes[label]+=int(any(flags));forced[label]+=int(all(flags))
  f=grade(t['rank']['body'][0])
  base[0]+=f and not grade(H);base[1]+=grade(H) and not f
  base[2]+=f and not grade(B);base[3]+=grade(B)and not f
 assert sizes=={0:(13 if use else 6),1:5,2:9,3:15}
 states=set()
 for u,h,b,z in itertools.product(*[range(sizes[q]-forced[q]+1) for q in [3,2,1]],range(forced[0],sizes[0]+1)):
  vals=(5-b+z,u+h,9-h+z,u+b)
  states.add((z,u+h+b,*vals))
 return sizes,forced,states,base
def alt(use):
 # build actual feasible quadruples by adding one candidate decision per question
 states={(0,0,0,0,0,0)}
 for k,t in S.items():
  if k not in A:continue
  d=A[k];lk=L[k]['ids']
  idlookup={v:k for k,v in lk.items()}
  alt=[idlookup[t['names'][i]]for i in t['rank']['body']if idlookup[t['names'][i]] not in ('H','B')][:2]
  def win(s):
   return bool(s in d['Y']and 'R'in d['N']and (s+'>R'in d['wins']or (use and s+'>R'not in d['measured'])))
  x,y=win('H'),win('B')
  choices={win(s)for s in ['H','B']+alt}
  if not x and not y and choices=={False}:continue
  states={(z+int(ok and not(x or y)),l+int(not ok and (x or y)),a+(ok>x),b+(ok<x),c+(ok>y),e+(ok<y))for z,l,a,b,c,e in states for ok in choices}
 return states
# independent integer table via Pascal recurrence
pp={};r=[1]
for n in range(138):
 for j,k in enumerate(itertools.accumulate(r)):pp[n-j,j]= k*20<=1<<n and j*2<n
 r=[a+b for a,b in zip([0]+r,r+[0])]
summary={}
for mode in (0,1):
 sizes,forced,states,base=primary(mode);assert states==alt(mode)
 mask={}
 for z,l,a,b,c,e in states:
  passed=test(a,b)and test(c,e)
  assert pp[a,b]==test(a,b)and pp[c,e]==test(c,e)
  mask.setdefault((z,l),set()).add(passed)
 grid=[]
 for z in range(sizes[0]+1):
  def cutoff(fn):
   yes=sorted(l for m,l in mask if m==z and fn(mask[z,l]))
   assert yes==list(range(len(yes)))
   return max(yes)
  grid.append(dict(added=z,pass_any_loss_pattern= cutoff(all),pass_some_loss_pattern=cutoff(any)))
 summary[['current','optimistic'][mode]]=dict(states=len(states),n=len(S.keys()&L.keys()),forced={str(i):forced[i]for i in range(4)},counts={str(i):sizes[i]for i in range(4)},grid=grid,choice=base,p=[float(tail(*base[i:i+2]))for i in (0,2)])
assert summary['optimistic']['choice']==[12,7,11,2] and summary['current']['n']==137
out=dict(script=sha(Path(__file__)),doc=sha(doc),verified=True,files=files,refs=refs,scenarios=summary)
o=D/'checks/requirements.json'
if o.exists():assert json.loads(o.read_bytes())==out
else:o.write_text(json.dumps(out,sort_keys=True,ensure_ascii=False,indent=1)+'\n')
print(sha(o))
for k,s in summary.items():print(k,s['states'],s['choice'],s['forced'],[(e['added'],e['pass_any_loss_pattern'],e['pass_some_loss_pattern'])for e in s['grid']])
