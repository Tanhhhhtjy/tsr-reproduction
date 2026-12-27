"""Read-only crosscheck without any generation, including source draft membership and text bytes."""
import os,sys,json,hashlib,collections,ast,re
from pathlib import Path
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
T=E/'future-tie-audit-20261215';L=E/'future-below-max-20261215';B=E/'judge-stage1-20261119/rebuild'
def read(p):return json.loads((R/p).read_bytes())
def sha(t):return hashlib.sha256(t.encode() if isinstance(t,str) else t).hexdigest()
def pin(p):return sha((R/p).read_bytes())
def put(p,v):
 if (R/p).exists():assert read(p)==v
 else:(R/p).write_text(json.dumps(v,sort_keys=True,indent=1)+'\n')
def check():
 from transformers import AutoTokenizer
 t=AutoTokenizer.from_pretrained(B/'run/models/Mf1',trust_remote_code=False,local_files_only=True)
 idx=read(T/'checks/rows.json');previous=read(T/'rows.json');Other=read(T/'options/rows.json');more=read(L/'rows.json')
 select={i for i,r in previous.items() if r['D1'] in ('NN','YY') and r['D2'] in ('NN','YY') and not Other.get(i,{}).get('risk',False)}
 sets=read('private/frame.json')
 assert len(sets)==59 and set(sets)==select
 for side,fn in [('B','data/iter1_future_tie_charcap_distinct/D2/train.json'),('C','data/iter1/D1/train.json')]:
  name=B/'run'/fn
  assert pin(name)==read(E/'dream-feasibility-20261215/admission.json')['inputs'][fn]
  actual={(sha(x['prompt']),sha(x['chosen'][-1]['content']),sha(x['rejected'][-1]['content'])) for x in map(json.loads,name.read_bytes().splitlines())}
  for i,r in sets.items():
   assert (sha(r['q']),sha(r[side]),idx[i]['negative']) in actual
   assert r['previous']==previous[i]['D1'][0]+previous[i]['D2'][0]
   assert r['hard']==(more.get(i,{}).get('status') in ['no_other','all_failed'])
   assert r['all14']==(r['hard'] and len(Other[i]['marks'])+more[i]['n']==12)
 cfg=read('protocol.json')
 assert read('freeze.json')['sha256']==pin('protocol.json')
 for k,v in cfg['pins'].items():assert pin(P/k)==v
 g=read('raw/base.json')
 assert pin('raw/base.json')==read('checks/gen-seal.json')['base']
 assert g['protocol']==pin('protocol.json') and g['model']==str((B/'run/models/Mf1').relative_to(P))
 led=read('resource-ledger.json');leases=[l for l in led['leases'] if l['status']=='SEALED']
 assert len(leases)==1 and led['seconds']==sum(x['seconds'] for x in led['leases'])
 z=leases[0];assert z['sha256']==pin('raw/base.json') and z['rc']==0 and z['start']>read('freeze.json')['utc']
 assert z['before'][1]==g['uuid']==z['uuid'] and not z['foreign_before'] and z['lease']==g['lease']
 assert pin('src/drive.py')==z['driver_sha'] and pin('src/worker.py')==g['source']==z['worker_sha']
 sums=collections.defaultdict(collections.Counter);visited=set();bad=[]
 for r in g['rows']:
  i,k=r['id'],r['slot'];src=sets[i]
  assert r['seed']==int(sha('dream-draft-20261215|'+i+'|0')[:8],16)%2147483647
  user=src['q'] if k=='A' else cfg['template'].format(q=src['q'],draft=src[k])
  prompt=t.apply_chat_template([{'role':'system','content':cfg['system']},{'role':'user','content':user}],tokenize=False,add_generation_prompt=True)
  assert r['formatted_hash']==sha(prompt) and t.encode(prompt)==r['prompt_ids']
  assert sha(r['text'])==r['output_hash'] and len(r['token_ids'])<=1024
  assert r['finish']=='stop' or r['finish']=='length' and len(r['token_ids'])==1024
  if t.decode(r['token_ids'],skip_special_tokens=True,clean_up_tokenization_spaces=False)!=r['text']:bad.append([i,k])
  sums[k].update(prompt_tokens=len(r['prompt_ids']),completion_tokens=len(r['token_ids']),requests=1)
  visited.add((i,k))
 assert len(visited)==len(g['rows'])==g['n']==177 and visited=={(i,k) for i in select for k in 'ABC'}
 assert sum(c['completion_tokens'] for c in sums.values())==g['output_tokens']
 v=dict(requests=len(visited),token_redecode_differences=bad,totals=sums,sha256=pin('raw/base.json'),prefix_layouts_verified=177,D1_D2_bound=59,script=pin('src/check_outputs.py'))
 put('checks/replay.json',v);print(v)
if __name__=='__main__':check()
