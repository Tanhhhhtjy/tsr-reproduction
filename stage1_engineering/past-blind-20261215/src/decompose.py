"""Post-review checks of difficulty and length. No new judgments."""
import collections,json,hashlib,statistics,os
from pathlib import Path
R=Path(__file__).resolve().parents[1];os.umask(0o077)
load=lambda f:json.loads((R/f).read_bytes())
pin=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert load('checks/independent.json')['rows']==pin(R/'rows.json')
u=load('rows.json')
q=[t for t in u if not t['risk']]
def count(f):
 x=[r for r in q if f(r)]
 return dict(n=len(x),current=collections.Counter(t['P1']['verdict'] for t in x),
  new_distance_median=statistics.median(r['P1']['dL'] for r in x) if x else None,
  more_than100=sum(t['P1']['dL']>100 for t in x),
  abs_at_most100=sum(abs(t['P1']['dL'])<=100 for t in x),
  near_by_both=sum(r['P1']['close'] for r in x))
clear=lambda t:t['P0']['verdict']=='plus_clear'
a=count(clear)
g=count(lambda t:clear(t) and t['P1']['verdict']=='plus_narrow')
report=dict(conditional_on_old_clear=a,chosen_still_wins_slightly=g,old_close_len=count(lambda t:abs(t['P0']['dL'])<=100),new_close_len=count(lambda t:abs(t['P1']['dL'])<=100),both_close=count(lambda t:max(abs(t[a]['dL']) for a in ('P0','P1'))<=100),scope='exploratory verification, no threshold changes',script=pin(Path(__file__)))
assert a['n']==load('results.json')['breakdown']['full']['P0']['clear_chosen']
assert sum(a['current'].values())==a['n']
assert a['current']['plus_narrow']==g['n']
assert a['near_by_both']==sum(load('results.json')['breakdown']['full']['clear_old_and_close_new'].values())
f=R/'checks/length.json'
if f.exists():assert json.loads(f.read_bytes())==report
else:f.write_text(json.dumps(report,indent=1,sort_keys=True)+'\n')
print(a,g,report['both_close']['n'])

