"""Compile decision, reporting keys and resources. Never triggers a forward."""
import math,sys,itertools,datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def check(file,expected):
 assert sha(R/file)==expected,file
 return read(file)
def timing():
 proto=protocol()
 assert not proto['training']and proto['device']=='cpu'
 end=read('checks/choice-end.json')
 assert end['finished']=='F'
 machine=end['runtime'];t=end['resources']
 h=machine['protocol'];tstamp=lambda s:datetime.datetime.fromisoformat(s).timestamp()
 assert machine==read('logs/choice-%s.json'%machine['pid'])
 assert machine['nice']>=15 and 0<machine['threads']==len(machine['cores'])<=12
 assert machine['card_seconds']==machine['api']==machine['train_steps']==machine['completions']==0
 assert not machine['cuda_initialized']
 assert h==sha(R/'protocol.json')
 section=check('checks/F-seal.json',end['seals']['F'])
 raw=read('inputs/F.json')
 claims=[];seen=set();allrows=[]
 for name,pin in sorted(section['files'].items()):
  b=check(name,pin)
  assert b['stage']=='F' and b['hostfile']=='logs/choice-%s.json'%machine['pid']
  assert set(b['rows'])==set(b['uids'])and not seen.intersection(b['uids'])
  seen.update(b['uids']);claims.append(b)
  assert 0<b['elapsed'] and b['tokens']<=b['padded']
  allrows+=[(R/'raw/F'/(uid+'.npy')).stat().st_size for uid in b['uids']]
 assert set(raw)==seen and len(raw)==417 and len(claims)==53
 assert [k['uids']for k in claims]==read('inputs/batches.json')
 assert all(tstamp(a['ts'])<=tstamp(b['start'])for a,b in zip(claims,claims[1:]))
 profile='logs/choice-%s.jsonl'%machine['pid']
 series=[json.loads(line)for line in (R/profile).read_bytes().splitlines()]
 assert [x['stage']for x in series]==['loading','ready']+['reading-F']*53+['sealed-F','sealed-choice']
 assert all(x['wall']<=y['wall'] and x['cpu']<=y['cpu']for x,y in zip(series,series[1:]))
 assert read('progress.json')==dict(**machine,**series[-1])
 assert t['wall']>=series[-1]['wall']and t['cpu']>=series[-1]['cpu']
 spent=math.fsum(k['elapsed']for k in claims)
 assert spent< t['wall']
 logical=[len(u['pre'])+len(v)for u in raw.values() for v in u['tail']]
 extra=[];witness={}
 for u,pin in sorted(section['witness'].items()):
  v=check('checks/'+u+'-witness.json',pin);assert v['ok']
  x=raw[v['uid']];l=[len(x['pre'])+len(c)for c in x['tail']]
  assert l[0]==l[1];extra+=l
  witness[u]=dict(length=l[0],max_abs=v['delta'],max_L=v['delta_L'],top_equal=v['top_equal'])
 assert len(extra)==10 and len(logical)==834
 previous=old(I,'resource-ledger.json')
 assert all(previous[k]==0 for k in ['api','gpu_seconds','new_training','new_reviewers'])
 cumulative={'earlier':sha(I/'resource-ledger.json'),'cpu_seconds':previous['cpu_seconds']+t['cpu'],
             'wall_sum_model_only':previous['elapsed_seconds_models_only']+t['wall'],
             'models':['dream-signal','dream-solve','dream-prose','dream-choice'],'not_including_other_analyses':True}
 total=sum(d['padded']for d in claims)+sum(extra)
 info=dict(protocol=h,pid=machine['pid'],runtime=machine['torch'],versions=machine['versions'],
   command='../judge-stage1-20261119/rebuild/env/bin/python -IBu src/run.py choice >logs/first-console.txt 2>&1',
   entered=machine['start'],ended=t['ts'],log=profile,log_hash=sha(R/profile),wall_seconds=t['wall'],cpu_seconds=t['cpu'],
   rss_peak_mib=t['rss_peak_mib'],minimum_available_mib_in_logs=min(j['free_mib']for j in series),
   logical_tokens=sum(logical),max_length=max(logical),min_length=min(logical),
   steps_without_padding=sum(d['tokens']for d in claims),padded_steps=sum(d['padded']for d in claims),witness_steps=sum(extra),
   total_padded_steps=total,batches=len(claims),elapsed_batches=spent,batch_throughput=total/spent,
   positions=len(logical),primary_bytes=sum(allrows),witnesses=witness,witness_positions=len(extra),
   cumulative=cumulative,training=0,completions=0,new_votes=0,gpu_seconds=0,external=0)
 return info
def main():
 cost=timing();lg=save('resource-ledger.json',cost)
 a=read('checks/independent.json')
 z=check('checks/result.json',a['result_check'])
 extra=read('checks/independent-sensitivity.json')
 pos=check('checks/independent-positions.json',a['position_check'])
 rr=check('checks/measures.json',z['tables'])
 r=check('checks/rows.json',z['rows'])
 quota=check('checks/quota.json',z['quota'])
 good=check('checks/sensitivity.json',extra['result'])
 assert a['verified']and extra['verified']
 assert z['result']==a['result']==rr['result']
 assert pos['first_positions']==834 and len(r)==139 and extra['readings']==417
 assert z['primary']==rr['choice']['all']['paired']['similarity']
 route=z['result']
 assert z['coverage']==rr['coverage']
 old_measure=old(I,'summary.json')['summary']
 assert old_measure['prose']['all']['prose']=={'native':41,'similarity':51}
 gates={'at_least_133_all_valid':z['coverage']['BHR']>=133}
 for comp in ['B','native']:
  b=z['primary'][comp]['strict']
  assert b['n']==86 and b['before']+b['net']==b['after']
  n=b['lost']+b['gained']
  n_ways=sum(math.comb(n,i)for i in range(b['gained'],n+1))
  assert abs(n_ways/2**n-b['p'])<=1e-13
  gates['better_than_'+comp]=(20*n_ways<=2**n and b['net']>0)
 assert route==('STOP_INSTRUMENT' if not gates['at_least_133_all_valid'] else 'DIRECTION_SUPPORTED_REVIEW_ONLY'if all(gates.values())else 'NO_JOINT_SUPPORT')
 core=rr['choice']['all'];w=rr['watch']['all']
 assert core['winners']=={'B':47,'H':39,'?':53}
 ar=core['arms'];count=good['usefulness'];ui=read('checks/ui.json')
 assert ui['real'] and ui['verified'] and ui['rows']==139 and ui['grids']==64 and ui['clicks']==1112
 for name,v in ui['pins'].items():assert sha(R/name)==v
 assert len(a['votes_inputs'])>0
 decision=dict(route=route,conditions=gates,frozen=cost['protocol'],model='M1 reconstructed 8B',setting='old dev, same-family isolated AI reviews',
  no_new_training_or_promotion=True,inputs=417,unit='one prompt',topics=139,comparisons=core['winners'],
  technical=dict(coverage=rr['coverage'],valid_drafts=pos['valid'],witnesses=cost['witnesses'],delta=pos['delta']),
  old_control=old_measure['prose'],primary={k:z['primary'][k]for k in ['B','native']},all_methods=ar,
  one_pass={k:v['accepted']for k,v in rr['choice']['one_ok']['arms'].items()},both_no=rr['choice']['both_no']['known'],
  support={k:x['ledger']for k,x in count.items()},
  risk={k:w[k]for k in ['B','native','similarity']},old_quota_table='checks/quota.json',
  corroboration={k:a[k]for k in ['paired_tables','risk_tables','quotas','award_checks','grade_votes','pair_votes','uid_count']}|dict(extra_cells=extra['cells']),
  technical_buffer_correction='See checks/input-attempt.json and ../../analysis/dream-choice-20261227/CAPACITY.md',
  provenance={k:sha(R/k)for k in ['freeze.json','checks/choice-end.json','checks/score-seal.json','checks/result.json','checks/sensitivity.json','checks/independent.json','checks/independent-positions.json','checks/independent-sensitivity.json','checks/ui.json','checks/cpu-tests.json','checks/rows.json','checks/quota.json','resource-ledger.json','src/finalize.py']})
 print('review',route,gates,save('summary.json',decision),'resource',lg)
if __name__=='__main__':main()
