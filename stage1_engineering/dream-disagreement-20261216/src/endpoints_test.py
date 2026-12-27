"""Refute implementation mistakes on fictitious outcome tables before using ballots."""
import sys,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import *
def row(y,u,swap=True,v='NN'):
 a=dict(length=dict(H=400,B=301,S=200,R=0),lengthgap=99,negative_source='M0',overlap_previous=[],votes=dict(H=y,B=u,S='NN',R=v),proposal={m:dict(votes='YY',usable=True,legal=True,complete=True,same=[]) for m in ('M1','Mf1')})
 def response(k,p):
  x,y=('SECOND','FIRST') if p else ('NEITHER','NEITHER')
  return dict(**resolve(x,y,k),codes=[x,y],fallback=False,proof_votes='YY' if p else None)
 a['policy']={m:{k:{w:response(k,swap and m=='M1' and w=='P' and k=='H') for w in 'DP'} for k in ('HS' if m=='M1' else 'H')} for m in ('M1','Mf1')}
 a['choice']=conditions(a);a['outcomes']={k:vote(a['votes'][v]) for k,v in a['choice'].items()};return a
assert not compare([row('YY','NN')]*6,'P','alwaysH')['main']['directional']
d=group([row('YY','NN')]*6+[row('NN','YY',False)]*6)
for name in ['F','D','alwaysH']:
 t=d['compares']['P-'+name]['main']
 assert t['gain']==6 and t['loss']==0 and t['directional'] and t['n']==12
assert d['methods']['P']['passed']==12 and d['decision_breakdown']['P']['all']['switch']==6
c=compare([row('NY','YY'),row('NN','UY'),row('YY','UU'),row('UN','NU')],'P','F')
assert c['uncertain_range_net']==[-3,2] and c['main']['net']==0
assert compare([row('NN','NN',v='YY')],'P','F')['strict_pair'] is None
assert diag({m:{i:dict(expected=x['correct'],state={'B':'keep','H':'replace',None:'both_abstain'}[x['correct']],codes=[1,2]) for i,x in example().items()} for m in ['M1']})['M1']['threshold_ok']
print('PASS paired gain and loss, three comparators, missing and uncertain votes, neutral fixtures, no assumed target improvement')

