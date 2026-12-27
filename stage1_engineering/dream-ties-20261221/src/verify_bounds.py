"""Recount without using joined old labels or the previous opportunity decomposition."""
import sys,json,hashlib,math
from pathlib import Path
from collections import Counter
from fractions import Fraction
R=Path(__file__).resolve().parents[1]
P=R.parent.parent
def f(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def j(p):return json.loads(p.read_bytes())
def dv(n,x):return R.parent/f'dream-{n}-20261216'/x
def a(n,x):
 d=dv(n,x)
 pins=dict((str(Path(row[66:])),row[:64]) for row in (R.parent/f'dream-{n}-20261216/SHA256SUMS').read_text().splitlines())
 assert f(d)==pins[x];return j(d)
def grade(s):return 'Y' if s=='YY' else 'N' if s=='NN' else 'U' if s is not None else None
def wins(b):
 if None in b:return 'unknown'
 return 'over' if min(b)>0 else 'under' if max(b)<0 else 'tie' if max(b)==min(b)==0 else 'split'
def main():
 b=j(R/'checks/bounds.json')
 assert f(R/'checks/vote-rows.json')==b['rows']
 for p,d in b['pins'].items():assert f(P/p)==d
 rows=j(R/'checks/vote-rows.json')
 prev=a('history-read','inputs/mapping.json')
 elig={i for i,x in prev.items() if x['early_match']==[]}
 answers=a('supply','rows.json')
 links=a('opportunity','private/links.json')
 comparisons=a('opportunity','rows.json')
 ratings=a('fresh','run/votes.json')
 queues=a('fresh','run/order.json')
 sources=a('fresh','run/slots.json')
 order={}
 for t in sources:
  if t['arm']=='h' and t['excluded'] is None:order[t['root'],t['key']]=t
 scores={z['key']:z['score'] for z in a('fresh','run/scores.json')}
 fresh={}
 risk=set(a('fresh','checks/ballots.json')['all_risk'])
 for i,u in queues.items():
  if i in risk:continue
  view=sorted([order[i,k] for k in u['h']['order'] if scores[k]==5],key=lambda z:z['slot'])
  if {grade(''.join(ratings[x['key']])) for x in view if x['key'] in ratings}>={'Y','N'}:fresh[i]=view
 assert len(fresh)==115
 assert elig=={v['i'] for v in rows if v['role']=='old'} and set(fresh)=={v['i'] for v in rows if v['role']=='fresh'}
 direct={};full=set()
 for v in rows:
  i=v['i']
  if i in fresh:
   selected=fresh[i];gs=[grade(''.join(ratings[x['key']])) if x['key'] in ratings else 'unread' for x in selected]
   assert [x['key'] for x in selected]==v['key']
   assert len(queues[i]['h']['order'])==v['m']
   assert v['all5']==(len(selected)==v['m'])
  else:
   u=answers[i];d=links[i];expected=comparisons[i]
   assert d['q']==v['q'] and d['tags']['H']==v['key'][0]
   unique={}
   for x in sorted(u['H'],key=lambda x:x['slot']):
    if x['reason']=='eligible' and x['score']==5:unique.setdefault(x['normalized'],x)
   selected=list(unique.values());gs=[grade(x['votes']) for x in selected]
   assert [x['answer'] for x in selected]==v['key']
   assert grade(d['vv']['H'])==gs[0]
   assert grade(d['vv'].get('R'))==v['R']
   if v['R'] is not None:
    assert d['tags']['R'] not in v['key'] and wins(expected['directions']['HR'])==v['old_direct']
    linked={}
    for role in ['H','A','B']:
     mm=d['tags'].get(role)
     if mm in v['key']:
      idx=v['key'].index(mm)
      if role=='A':assert selected[idx]['answer']==mm and 'A' not in d['vv']
      else:assert gs[idx]==grade(d['vv'][role])
      linked[mm]=dict(grade=gs[idx],tag=role,outcome=wins(expected['directions'][role+'R']))
    direct[i]=linked
   else:assert 'R' not in d['tags'] and v['old_direct']==None
   # Current_all_5 is measured on original seven, not just valid slots.
   if all(x['score']==5 for x in u['H']):full.add(i)
   assert v['all5']==(i in full)
  assert gs==v['g'] and [x['slot'] for x in selected]==v['slot']
  assert [x['L'] if 'L' in x else x['chars'] for x in selected]==v['chars']
  assert (v['Y'],v['N'],v['U'])==tuple(gs.count(y) for y in 'YNU')
 rec={}
 for g,sub in b['counts'].items():
  z=[v for v in rows if v['role']=='old' and (g=='all' or (v['i'] in full)==(g=='all5'))]
  assert sub['n']==len(z)
  def count(f):return sum(int(f(h)) for h in z)
  assert sub['possible_Y']==count(lambda h:'Y'in h['g'])
  assert sub['possible_pass_fixed']==count(lambda h:'Y'in h['g'] and h['R']=='N')
  assert sub['possible_both_within']==count(lambda h:set(h['g'])>={'Y','N'})
  assert sub['N_at_top']==count(lambda h:'N'in h['g'])
  assert sub['available']==sum(len(h['g']) for h in z)
  for m,x in enumerate(['H','shortest','longest']):
   pick=lambda t:t['g'][0 if not m else t['chars'].index([min,max][m-1](t['chars']))]
   assert dict(Counter(pick(t) for t in z))==sub['selectors'][x]['grade']
   assert count(lambda t:pick(t)=='Y' and t['R']=='N')==sub['selectors'][x]['joint']
  uni=0;ua=0;ul=0
  for t in z:
   n=len(t['g'])
   for k,y in enumerate(t['g']):
    ua+=Fraction(y=='Y',n)
    ul+=Fraction(y=='Y' and t['R']=='N',n)
    for u,l in enumerate(t['g']):
     if k!=u:uni+=Fraction(y=='Y' and l=='N',n*(n-1))
  for v,k in [(uni,'uniform_pair'),(ua,'uniform_Y'),(ul,'uniform_joint')]:assert abs(float(v)-sub[k])<1e-12
  # Opportunities specifically among the directly inverted prior pairs.
  bad=[v for v in z if v['old_direct']=='under']
  d=Counter((v['R'] if v['R'] else '-')+('+' if v['Y'] else '-') for v in bad)
  tryable=[v for v in bad if v['Y']]
  mapped=[t['outcome'] for v in tryable for k,t in direct[v['i']].items() if t['grade']=='Y']
  rec[g]=dict(verified_n=len(z),direct_R_wins=len(bad),R_by_available_Y=d,known_Y_vs_R=Counter(mapped),alt_good_not_directly_compared=sum(v['Y'] for v in tryable)-len(mapped),uniform={'first':str(ua),'with_fixed':str(ul),'own_pair':str(uni)})
 write=dict(verified=True,code=f(Path(__file__)),bb=f(R/'checks/bounds.json'),direct_by_id=direct,checks=rec)
 dest=R/'checks/bounds-independent.json'
 if not dest.exists():dest.write_text(json.dumps(write,indent=1,sort_keys=True)+'\n')
 assert j(dest)==write
 print('VERIFIED',len(direct),rec)
if __name__=='__main__':main()

