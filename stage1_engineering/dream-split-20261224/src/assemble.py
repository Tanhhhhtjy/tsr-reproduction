import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""Construct a compact receipt. Derive decisions and failures a second way from slot matches."""
import collections
from fractions import Fraction
def tally():
 d=protocol()
 pri=read('results.json');vf=read('checks/independent.json')
 cv=read('checks/coverage.json');ps=read('checks/analysis-implementation.json')
 ab=read('checks/agreement-decisions.json')
 states=read('checks/by-state.json');sources=read('checks/by-source.json')
 ledger=read('resource-ledger.json')
 for k,h in ps['implementation'].items():
  assert sha(R/'src'/(k+'.py'))==h
 assert vf['ok'] and vf['route']==pri['route']
 assert cv['extraction_ok']==(pri['route']!='STOP_INSTRUMENT')
 assert cv['gpu_h']==ledger['hours']==0
 assert sum(t['n_decode']for t in cv['calls'].values())==vf['generated_ids']
 assert (sum(t['repeated_calls_avoided']for t in cv['calls'].values())==128)
 assert sum(t['cap_hits']for t in cv['calls'].values())==sum(x['caps']for x in pri['arms'].values())
 source={z['group']:z for z in sources}
 keys={r['view']:r for r in states}
 ids={r['id']:r for r in ab['rows']}
 assert set(keys)==set(ids) and len(ids)==128
 result={}
 matched={}
 facts={g:[q for q in keys if keys[q]['group']==g]for g in source}
 for q,v in keys.items():
  j=v['joint']['pick'];s=v['split']['pick']
  same=None if j!=s else j
  matched[q]={'joint':j,'split':s,'same':same}
  assert all(ids[q][k]==u for k,u in matched[q].items())
  assert ids[q]['mode']==('same' if same!=None else 'neither'if j==s else 'joint' if s==None else 'split' if j==None else 'conflict')
  assert ids[q]['outside']==(j==s==None and bool(v['joint']['read'] and v['split']['read']) and v['joint']['pred']==v['split']['pred'])
 oksets={};errors={};supply={}
 for lane in ['joint','split','same']:
  selected={k for k in matched if matched[k][lane]!=None}
  ok={k for k in selected if matched[k][lane]==keys[k]['label']}
  error=selected-ok
  never=sum(set(s).issubset(ok)for s in facts.values())
  once=sum(not set(s).isdisjoint(error)for s in facts.values())
  oksets[lane]=ok;errors[lane]=error;supply[lane]=selected
  result[lane]=dict(supplied=len(selected),right=len(ok),wrong=len(error),abstain=128-len(selected),precision=len(ok)/len(selected)if selected else None,allfour=never,ever_wrong=once)
 for lane in ['joint','split']:
  assert cv['views'][lane]['readable']==pri['arms'][lane]['readable']
  assert cv['views'][lane]['strict']==pri['arms'][lane]['labelled']
  assert result[lane]['right']==pri['by_world'][lane]
  assert result[lane]['allfour']==pri['by_source'][lane]
  assert sum(cv['views'][lane]['readable_no_choice'].values())==pri['arms'][lane]['no_match']==cv['views'][lane]['readable']-len(supply[lane])
  fewer=len(errors[lane]-errors['same'])
  cost=len(oksets[lane]-oksets['same'])
  result[lane].update(fewer_error=fewer,also_lose=cost,cost_above=str(Fraction(cost,fewer))if fewer else None)
  assert errors['same'].issubset(errors[lane])and oksets['same'].issubset(oksets[lane])
 assert result['same']['allfour']==pri['by_source']['both']
 assert result['same']['supplied']==cv['blind']['same']
 if cv['extraction_ok']:
  stored=read('checks/agreement.json')['output']
  for k,v in result.items():assert stored[k]==v
  assert stored['same_unlisted']==cv['unlisted_consensus']
  for m in cv['blind']:
   selection={q for q,r in ids.items()if r['mode']==m}
   want=dict(n=len(selection),joint=len(selection&oksets['joint']),split=len(selection&oksets['split']))
   assert stored['partitions'].get(m,dict(n=0,joint=0,split=0))==want
 else:result=None
 diag=pri['diagnostic_only']
 for first,second,field in [('split','joint','count_only'),('joint','split','color_only')]:
  assert sum(all(keys[q][first]['Count']and keys[q][second]['Color']for q in s)for s in facts.values())==diag[field]
 for dim in ('op','rule','first','stratum'):
  for v,b in pri['slices'][dim].items():
   ss=set(t['group']for t in sources if str(t[dim])==v)
   for name in ('joint','split'):
    assert b['source'][name]==sum(set(facts[z]).issubset(oksets[name])for z in ss)
    assert b['views'][name]==sum(len(set(facts[z])&oksets[name])for z in ss)
 check=dict(verified=True,independent_readout=sha(R/'checks/independent.json'),secondary_match=bool(result),coverage=sha(R/'checks/coverage.json'),approval='no training, no release, no formal measurement',analysis=sha(Path(__file__)),truth_ids=128,agree_rule=sha(R/'checks/agreement-seal.json'),ledger=sha(R/'resource-ledger.json'))
 vc=save('checks/secondary.json',check)
 out=dict(status='COMPLETE',route=pri['route'],decision_source='analysis/'+R.name+'/DECISION.md',
   protocol=sha(R/'protocol.json'),verified=vc,model=d['model'],data='32 synthetic sources x 4 worlds. No real prompt or historical judgement re-scored.',
   api=0,training=0,heldout=0,further_action='none',scope='structured pilot only',extraction_ok=cv['extraction_ok'],coverage=cv['views'],
   operation=dict(hardware=pri['hardware'],calls=cv['calls'],physical=256,technical_prefix_witnesses=4,avoided=128,elapsed_s=cv['total_wall_s'],gpu_h=cv['gpu_h'],cpu_process_s=cv['process_cpu_s'],peak_mib=cv['peak_mib']),
   joint_and_split=cv['blind'],agreement_when_valid=result,
   paired=(dict(sources=pri['by_source'],worlds=pri['by_world'],fields=pri['terms'],reuse=diag,empirical_ranges=pri['intervals'])if cv['extraction_ok']else None),
   predeclared_predicate=pri['predeclared'],received=sha(R/'raw/outputs.json'),raw_count_tables=sha(R/'results.json'))
 print(save('summary.json',out),out['route'])
if __name__=='__main__':tally()
