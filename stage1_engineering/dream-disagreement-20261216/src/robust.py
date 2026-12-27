"""Explanatory calculations, locked before ballot join. No new selection or evaluation."""
import sys,os,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import *
from math import comb
def exact_dist(x,k):
 assert 0<=k<=len(x)
 nm=x.count(-1);ng=x.count(1);nz=x.count(0);assert nm+ng+nz==len(x)
 d=collections.Counter()
 for j in range(min(k,ng)+1):
  for i in range(min(nm,k-j)+1):
   z=k-i-j
   if 0<=z<=nz:d[j-i]+=comb(ng,j)*comb(nm,i)*comb(nz,z)
 assert sum(d.values())==comb(len(x),k)
 return d
def random_ref(rows,key,layered):
 by=collections.defaultdict(list)
 score=0
 for r in rows:
  bin_=-1 if r['lengthgap']<-100 else 1 if r['lengthgap']>100 else 0
  v=r['outcomes']
  by[bin_ if layered else 0].append((v['alwaysH']-v['F'],r['choice'][key]=='H'))
  score+=v[key]-v['F']
 hist={0:1};sizes={}
 for k,z in by.items():
  outcomes=[i for i,j in z];n=sum(j for i,j in z)
  sizes[k]=dict(n=len(z),moved=n,g_available=outcomes.count(1),l_available=outcomes.count(-1),expected=n*sum(outcomes)/len(z))
  sub=exact_dist(outcomes,n);acc=collections.Counter()
  for i,l in hist.items():
   for j,e in sub.items():acc[i+j]+=l*e
  hist=acc
 assert hist[score]>=1
 return dict(scores=score,counts=sizes,mu=sum(n*k for k,n in hist.items())/sum(hist.values()),at_least=sum(n for k,n in hist.items() if k>=score)/sum(hist.values()),random_net=hist)
def split(rs):
 c={}
 for k in ('BH','HB','BB','HH'):
  a=[r for r in rs if r['choice']['D']+r['choice']['P']==k]
  p=paired([r['outcomes']['P'] for r in a],[r['outcomes']['D'] for r in a])
  c[k]=dict(n=len(a),vs_direct=p,proofs={way:tab([r['policy']['M1']['H'][way]['proof_votes'] for r in a if r['choice'][way]=='H']) for way in ('D','P')},reference=tab([r['proposal']['M1']['votes'] for r in a]))
 changed=c['BH']['n']+c['HB']['n']
 return dict(cells=c,changed=changed,wilson=p_int(len(rs),changed))
def profile(rs):
 f=collections.defaultdict(collections.Counter)
 for r in rs:
  v=r['votes'];alt=any(v[t]=='YY' for t in ['B','H'])
  k='has_good' if alt else 'both_bad' if v['B']==v['H']=='NN' else 'unresolved'
  for a,m in r['proposal'].items():
   p=f[a+'|'+k];p.update(n=1,complete=m['complete'],under_cap=m['chars']<=2500,admissible=m['legal']==True,different_candidate=not m['same'],joint_positive=m['votes']=='YY',verified_new=int(m['votes']=='YY' and m['legal']==True and not set(m['same'])&{'B','H'}),known=int(m['legal']!=None),length_excluded_good=int(m['complete'] and m['votes']=='YY' and m['chars']>2500))
 return f
def proof(rs):
 out={}
 for rival in 'HS':
  for w in 'DP':
   z=collections.defaultdict(collections.Counter)
   for r in rs:
    t=r['policy']['M1'].get(rival,{}).get(w)
    if not t or t['state']!='replace':continue
    gap=vote(r['votes'][rival])-vote(r['votes']['B'])
    k=['tie','gain','loss'][gap]
    if gap==0:k+='_'+('bothgood' if r['votes'][rival]=='YY' else 'not_bothgood')
    z[k].update(n=1,confirmed=t['proof_votes']=='YY',refuted=t['proof_votes']=='NN',other=not certain(t['proof_votes']))
   out[rival+w]=z
 return out
def other(rs):
 v=[r for r in rs if 'S' in r['votes']]
 def vec(k):return [max(r['outcomes'][k],r['outcomes']['F']) for r in v]
 return dict(common=len(v),BH=sum(vec('alwaysH')),BS=sum(vec('alwaysS')),paired_ceiling=paired(vec('alwaysH'),vec('alwaysS')),P=sum(t['outcomes']['P'] for t in v),SP=sum(t['outcomes']['SP'] for t in v),B=sum(t['outcomes']['F'] for t in v))
def score(rs):
 r0={key:{l:random_ref(rs,key,l=='conditioned') for l in ['unconditional','conditioned']} for key in ['D','P','FD','FP']}
 a=[x for x in rs if all('invalid'!=x['policy']['M1']['H'][k]['state'] and not x['policy']['M1']['H'][k]['fallback'] for k in 'DP')]
 return dict(moves=split(rs),permutation=r0,concordant_valid=compare(a,'P','D'),reference=profile(rs),proof_transfer=proof(rs),common_s=other(rs))
def main():
 pin=(R/'checks/robustness-pin.sha256').read_text().split()[0]
 assert pin==hfile(P/'analysis'/R.name/'ROBUSTNESS.md')=='f9e17f4a2573c500237262d43b9c48a6096d230701ee5be988a2da0d50a5783c'
 d=read(R/'rows.json')
 out={part:score([v for v in d.values() if v['panel']==part]) for part in ('extension','old')}
 write(R/'robustness.json',dict(rows=hfile(R/'rows.json'),plan=pin,panels=out,code=hfile(Path(__file__))))
 print('pass',len(d))
if __name__=='__main__':main()

