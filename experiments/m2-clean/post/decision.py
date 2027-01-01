"""Reconstruct integer gates once from aggregate metrics and once from primary response rows."""
from pathlib import Path
import sys,collections,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
import gates
def metrics():
 stats=read(V/'open-stats.json')
 panels=read(V/'benchmark-stats.json')['per_model'];raw=read(V/'decoded.json')['panels']
 score={}
 for judge in JUDGES:
  x=stats['judges'][judge]['C5-vs-M1']['mean']['counts']
  assert x['n']==918
  score[judge]=int(2*x['cap']['wins']+x['cap']['ties'])
 score['over']=sum(raw[n]['counts']['open']['n_over']for n in MODELS)
 score['ifeval']=sum(panels[n]['IFEval']['prompts']for n in MODELS)
 score['parsed']=1200-sum(panels[n]['GSM8K']['unknown']for n in MODELS)
 score['exact']=sum(panels[n]['GSM8K']['correct']for n in MODELS)
 return score
def recount_from_rows():
 totals=collections.Counter();seen={};masks={};answer={}
 for actor in ALL:
  z=gen(actor);assert len(z)==1600
  for r in z:
   assert len(r['text'])==r['chars']
   if r['dataset']=='open':
    l=len(r['text'])
    assert (actor,r['key'])not in masks
    masks[actor,r['key']]=bool(r['text'].strip()) and r['stop']=='EOS' and l<=2500
    answer[actor,r['key']]=r['output_sha256']
    if actor in MODELS:totals['over']+=int(l>2500)
  if actor not in MODELS:continue
  seen[int(actor[-2:])]=[sum(r['dataset']==k for r in z)for k in ('open','IFEval','GSM8K')]
  for r,y in zip(rows(source_result(actor,'ifeval')),results_by(actor,'IFEval'),strict=True):
   assert r['key']==y['key']and r['output']==y['output_sha256']
   assert r['strict'] and r['ok']==all(r['strict'])
   totals['ifeval']+=int(all(r['strict']))
  for r,y in zip(rows(source_result(actor,'gsm8k')),results_by(actor,'GSM8K'),strict=True):
   assert r['key']==y['key']and r['output']==y['output_sha256']
   pred=r['prediction']
   totals['parsed']+=int(pred is not None)
   totals['exact']+=int(pred is not None and th(pred)==r['gold_digest'])
 effects={};robust={}
 for judge in JUDGES:
  outcomes={};effects[judge]={}
  src=O/'judges'/(judge+'.jsonl')
  assert file(src)==read(V/'judge.json')['judges'][judge]['sha256']
  for r in itertools.chain(rows(src),rows(D/'reference'/(judge+'.jsonl'))):
   a,b,q=r['left'],r['right'],r['q'];assert (a,b,q)not in outcomes
   xx,yy=masks[a,q],masks[b,q]
   assert (answer[a,q],answer[b,q])==(r['lsha'],r['rsha'])
   assert (xx,yy)==(r['valid_a'],r['valid_b'])
   if r['identical']or not r['score_valid']:v=0
   else:v=int(r['d_ab']>-r['d_ba_oriented'])-int(r['d_ab']<-r['d_ba_oriented'])
   credit=1+(v if xx and yy else int(xx)-int(yy))
   assert credit==1+r['cap'] and v==r['raw']
   outcomes[a,b,q]=credit
   if a in MODELS and b=='M1':totals[judge]+=credit
   tag='C5'if a in MODELS else'A2';ref='M1' if b=='M1'else'A2'
   x=effects[judge].setdefault(tag+'-vs-'+ref,collections.defaultdict(collections.Counter))
   cell='both'if xx and yy else'only_left' if xx else'only_right' if yy else'neither'
   x[cell]['n']+=1
   x[cell]['raw_'+str(v)]+=1;x[cell]['cap_'+str(credit-1)]+=1
   x[cell]['invalid']+=int(not r['score_valid'])
   x[cell]['change_twice']+=credit-(v+1)
  assert len(outcomes)==2754
  for k,eff in effects[judge].items():
   assert sum(x['n']for x in eff.values())==918
   for name in ('both','only_left','only_right','neither'):
    eff[name]['n']+=0
   w=sum(x['cap_1'] for x in eff.values())
   t=sum(x['cap_0'] for x in eff.values())
   assert 2*w+t==round(read(V/'open-stats.json')['judges'][judge][k]['mean']['scores']['cap_win']['point']*1836)
  fail=effects[judge]['C5-vs-M1']['both']['invalid']
  robust[judge]=[totals[judge]-fail,totals[judge]+fail]
 return {k:totals[k]for k in gates.TARGET},seen,effects,robust
def go():
 guard()
 assert file(D/'protocol.json')==PROT and read(R/'inference-seal.json')['protocol']==PROT
 assert read(V/'resources.json')['verified'] and read(V/'training.json')['passed']
 assert read(V/'judge.json')['layout']['paired']==1836 and read(V/'benchmarks-second.json')['verified_differences']==27
 assert read(V/'open-stats.json')['n_groups']==18
 assert read(V/'transitions.json')['preserved_original']
 x=metrics()
 y,seen,effects,robust=recount_from_rows()
 assert x==y and gates.TARGET==protocol()['development']['thresholds']
 decision=gates.verdict(x,n_by_seed=seen,complete=True)
 assert decision['gates']==[y['J-Raw']>=1139 and y['J-PairCal']>=1174,y['over']<=91,y['ifeval']>=330 and y['parsed']>=864 and y['exact']>=372]
 delta={k:(y[k]-z if k!='over'else z-y[k])for k,z in gates.TARGET.items()}
 dump(V/'integer-gates.json',dict(aggregated=x,from_rows=y,complete=seen,margins=delta,verdict=decision,cap_missing_sensitivity=robust))
 dump(V/'cap-effect.json',effects)
 print('GATES',js(decision))
if __name__=='__main__':go()
