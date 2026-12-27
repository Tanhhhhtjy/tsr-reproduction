from pathlib import Path
import sys,json,gzip,collections,re,hashlib
sys.path.insert(0,str(Path(__file__).parent))
from common import *
from validation import margin,metrics,boot_paired
from transformers import AutoTokenizer
def load(n):return json.loads((E/n).read_text())
a=load('audit.json');ix=load('index.json');p=load('preflight.json');rows=read_rows();o=load('overlaps.json');sch=load('schedule.json')
pin=load('sources.json');card=(E/'sources/README.md').read_bytes()
assert all(sha(E/'sources'/Path(k).name)==v['sha256'] for k,v in pin.items())
assert hashlib.sha1(f'blob {len(card)}\0'.encode()+card).hexdigest()==pin['README.md']['git_oid']
assert b'license: cc-by-4.0' in card
# Reconstruct from raw preference (not statement) by a separate combinations check.
from itertools import combinations
for r in rows:
 votes=[j['strength'] for j in r['all_preferences_unprocessed'] if j['strength']!=-100]
 windows=list(combinations(votes,min(len(votes),3)))
 tight=min(max(x)-min(x) for x in windows)
 assert r['preference_strength'] in {round(sum(x)/len(x)) for x in windows if max(x)-min(x)==tight}
assert len(ix)==len({r['group'] for r in ix})
retained={v['row'] for v in ix}
for i,_,target,_,kind,score in o:
 assert score>=.8
 if target.startswith('ref:'):assert i not in retained
 elif i in retained:assert int(target[3:]) not in retained
cross=collections.defaultdict(set)
for i,_,target,_,m,_ in o:
 if target.startswith('ref:'):
  cross[m].add(i);cross['TSR' if target.startswith('ref:TSR/') else 'public'].add(i)
assert len(cross['exact']|cross['near'])==a['external_direct_unique_rows']
orient=collections.Counter()
for line in (E/'directed-pairs.jsonl').read_text().splitlines():
 d=json.loads(line);r=rows[d['row']];expected='response_1' if r['preference_strength']<0 else 'response_2'
 assert r['preference_strength'] and d['chosen']==expected and d['rejected']!=d['chosen']
 assert key(r[d['chosen']])==d['chosen_sha256'] and key(r[d['rejected']])==d['rejected_sha256']
 orient[(d['split'],expected)]+=1
for v in ix:
 if v['role']=='replay_pool':
  assert rows[v['row']]['preference_strength']==0
  assert not any(t in rows[v['row']]['prompt'] for t in ('<|system|>','<|user|>','<|assistant|>'))
assert not set(sch['train_pair_order'])&set(sch['replay_pool_order'])
assert not (set(sch['train_pair_order'])|set(sch['replay_pool_order']))&set(sch['validation_direct'])
assert p['step_count']==1 and p['update_persisted'] is False and p['data_index_sha']==sha(E/'index.json') and p['config_sha']==sha(E/'config.json')
assert len(p['timings'])==9 and len(load('pilot.json')['rows'])==8 and load('pilot.json')['updates']==0
assert load('launch.json')['exit_code']==load('pilot-launch.json')['exit_code']==0
assert p['pre_update_max_abs_logit_diff_vs_B0']=={'judge':0.0,'generation':0.0}
assert p['gradient_norm']>0 and p['max_probe_parameter_change']>0 and p['peak_reserved_GiB']<p['capacity_GiB']
tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True)
check=[]
for i in sch['train_pair_order'][:20]+sch['validation_direct'][:20]+load('smoke-inputs.json')['pairs']:
 r=rows[i];f,x,lab=messages(tok,r,'judge');g,y,k=messages(tok,r,'judge',True)
 assert {lab,k}=={'A','B'} and f[:-1]==x and g[:-1]==y and len(x)+2<=CAP and len(y)+2<=CAP
 for label in ['A','B']:assert len(tok.encode(label,add_special_tokens=False))==1
 # Reference test for optimized next-token slicing in mixed SFT.
 for ids,prefix in [(f+[tok.eos_token_id],x),(g+[tok.eos_token_id],y)]:
  assert ids[len(prefix):]==[ids[-2],tok.eos_token_id] and list(range(len(ids)-1))[-2]==len(prefix)-1
 check.append(i)
assert margin(4,2,1,5)==-margin(1,5,4,2) and margin(4,2,4,2)==0
assert metrics([dict(logits=[4,2,1,5],winner=1),dict(logits=[3,4,10,6],winner=2)])['balanced_accuracy']==1
assert boot_paired([0,1],[0,1])=={'point':0.0,'lo':0.0,'hi':0.0}
assert load('eta.json')['judgment_views']==2*len(sch['train_pair_order'])
oe={k:len(v) for k,v in cross.items()}
res=dict(status='passed',sample_format_checks=len(check),reconstructed_rows=len(rows),direct_overlap_unique=oe,exact_and_near_unique=len(cross['near']&cross['exact']),near_only=len(cross['near']-cross['exact']),TSR_and_public=len(cross['TSR']&cross['public']),clean_winner_counts={str(k):n for k,n in orient.items()},scope='local CPU source/data/logic checks and real GPU mixed-step and neutral replay receipts, no judgment-quality results',no_external_evaluation=True,quality_claims_verified=False,formal_training=False,source_field_scope='Human label provenance based on publisher and raw numeric votes; no independently signed rater identities.',artifacts={x:sha(E/x) for x in ['config.json','sources.json','audit.json','model-integrity.json','directed-pairs.jsonl','overlaps.json','schedule.json','evaluation-plan.json','index.json','preflight.json','pilot.json','eta.json','src/audit.py','src/validation.py','src/preflight.py','src/common.py','src/verify.py']})
dump(E/'verification.json',res);print(json.dumps({k:v for k,v in res.items() if k!='artifacts'},ensure_ascii=False))
