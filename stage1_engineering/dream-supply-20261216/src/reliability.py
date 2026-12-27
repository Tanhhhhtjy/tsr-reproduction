"""Audit reviewer separation, coverage and reliability. No use in selection."""
import sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def stats(vals):
 if not vals:return None
 def base(pairs):
  n=len(pairs);k=sum(x==y for x,y in pairs)
  a,b=(collections.Counter(s) for s in zip(*pairs))
  chance=sum(a[t]*b[t] for t in a)
  return dict(agree=k,n=n,rate=k/n,kappa=(k*n-chance)/(n*n-chance) if chance<n*n else None,matrix=dict(collections.Counter(''.join(z) for z in pairs)))
 return dict(ternary=base(vals),acceptance=base([v.replace('U','N') for v in vals]))
def main():
 cfg=read(R/'checks/supply-pack.json');rows=read(R/'rows.json')
 assert read(R/'checks/independent.json')['ok']
 seals=read(R/'checks/seals.json');ident=set();seen=[]
 assert len(cfg['teams'])==2
 for a in cfg['teams']:
  covered=set()
  for seat in a:
   p=R/'review'/seat;r=read(p/'receipt.json');q=read(p/'packet.json');votes=read(p/'votes.json')
   assert r['utc']>=cfg['sealed_utc'] and r['votes']==hfile(p/'votes.json')==hfile(p/'progress.json')
   assert hfile(p/'receipt.json')==seals[seat]['receipt'] and hfile(p/'packet.json')==r['packet']==cfg['seats'][seat]['sha256']
   assert set(votes)=={v['id'] for v in q} and len(q)==len(votes)==len(set(v['prompt'] for v in q))==r['n']
   for v in q:
    i=v['id'];assert i not in ident and set(v)=={'id','prompt','answer'} and votes[i][0] in ('Y','N','U','X') and 3<=len(votes[i][1])<=220
    ident.add(i);k=digest(v['prompt']),digest(v['answer']);assert k not in covered
    covered.add(k)
  seen.append(covered)
 assert seen[0]==seen[1] and 2*len(seen[0])==len(ident)==cfg['total']
 tally={};slots=0
 for i,x in rows.items():
  for k in 'BH':
   for t in x[k]:
    if 'votes' not in t:continue
    slots+=1
    e=tally.setdefault((i,t['answer']),[t['votes'],bool(t.get('prior_key'))])
    assert e==[t['votes'],bool(t.get('prior_key'))]
 v=list(tally.values())
 item=dict(n_eligible_slots=slots,n_unique=len(v),total_reviews=len(ident),n_seats=len(cfg['seats']),all_independent_sessions=True,one_question_per_seat=True,all_records_unique_audited=True,all_unique=stats([k for k,_ in v]),prior_unique=stats([k for k,p in v if p]),new_unique=stats([k for k,p in v if not p]),binding=hfile(R/'rows.json'),script=hfile(Path(__file__)))
 write(R/'checks/reliability.json',item);print(item['n_unique'],item['all_unique'])
if __name__=='__main__':main()
