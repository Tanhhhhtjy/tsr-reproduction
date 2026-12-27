"""Reconstruct the full physical sequence, without the chat template rendering library or the worker source."""
import sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_inputs import *
def verify(stage):
 from transformers import AutoTokenizer
 cfgA=cfg[stage];chk=stage.startswith('verify')
 other=stage.endswith('F');model='Mf1' if other else 'M1'
 source=M/model;raw=data('raw/'+stage+'.json')
 allow=data('checks/'+stage+'-allow.json')
 assert cfgA['model']==model and raw['model']==str(source.relative_to(P))
 assert (cfgA['temperature'],cfgA['max_tokens'])==((0,512) if chk else (1,1024))
 assert raw['protocol']==pin==allow['protocol'] and raw['source']==hs('src/worker.py')
 assert allow['screen']==hs('checks/safe.json') and allow['safety_ok']
 who=data('checks/safe.json')['allow']
 scratch={}
 if chk:
  assert allow['scratches']==hs('checks/scratch-safe.json')
  use=data('checks/scratch-safe.json')['allow'];assert set(use)<=set(who)
  scratch={r['id']:r['text'] for r in data('raw/scratch'+('F' if other else '')+'.json')['rows'] if r['finish']=='stop' and r['text'].strip() and not re.search(r'<<<|>>>|<\||\|>|\x00',r['text'])}
  assert set(data('checks/'+stage+'-fallback.json'))==set(use)-set(scratch)
  who=use
 t=AutoTokenizer.from_pretrained(source,local_files_only=True,trust_remote_code=False)
 assert t.bos_token_id==128000
 archive=data('private/initial.json')
 markers=data('inputs/mechanical.json')
 expected={}
 for i in who:
  if not chk:
   expected[i,'solo']=(archive[i]['q'],int(h('dream-disagreement-20261216|'+i+'|0')[:8],16)%2147483647)
 def jobs(i,rec,choices,arms):
  for x in choices:
   for order in ('B'+x,x+'B'):
    for arm in arms:
     extra=cfg['prompts']['optional'].format(scratch=scratch[i]) if arm=='P' else ''
     txt=cfg['prompts']['checker'].format(q=rec['q'],first=rec[order[0]],second=rec[order[1]],extra=extra)
     expected[i,arm+order]=(txt,None)
 if chk:
  for i in who:jobs(i,archive[i],('H' if other or 'S' not in archive[i] else 'HS'),'DP' if i in scratch else 'D')
  for i,row in markers.items():jobs(i,row,'H','D')
 leased=[x for x in data('resource-ledger.json')['leases'] if x['arm']==stage and x['status']=='SEALED']
 assert len(leased)==1;z=leased[0]
 assert z['sha256']==hs('raw/'+stage+'.json')==data('checks/'+stage+'-seal.json')[stage]
 assert raw['uuid']==z['uuid']==z['before'][1] and raw['lease']==z['lease'] and z['worker_sha']==raw['source'] and z['driver_sha']==hs('src/drive.py')
 assert not z['foreign_before'] and int(z['before'][-2])<=16 and z['before'][-1]=='0' and z['rc']==0
 assert data('freeze.json')['at']<allow['utc']<z['start']<z['end'] and hs('inputs/'+stage+'.json')==allow['jobs']
 assert raw['n']==len(expected)==len(raw['rows'])==allow['n']
 seen=set();counts=collections.Counter()
 for row in raw['rows']:
  pair=row['id'],row['slot'];expected_text,expected_seed=expected[pair];assert pair not in seen
  seen.add(pair)
  physical='<|system|>\n'+cfg['system']+'<|end_of_text|>\n<|user|>\n'+expected_text+'<|end_of_text|>\n<|assistant|>\n'
  assert row['seed']==expected_seed
  assert row['formatted_hash']==h(physical) and row['prompt_ids']==[128000]+t.encode(physical,add_special_tokens=False)
  assert len(row['prompt_ids'])+cfgA['max_tokens']<=8192
  assert h(row['text'])==row['output_hash']
  actual=t.decode(row['token_ids'],skip_special_tokens=True,clean_up_tokenization_spaces=False)
  assert actual==row['text'] or (row['finish']=='length' and actual.rstrip('\ufffd')==row['text'].rstrip('\ufffd')),pair
  counts['terminal_partial_utf8']+=int(actual!=row['text'])
  assert row['finish'] in ('stop','length') and len(row['token_ids'])<=cfgA['max_tokens']
  if row['finish']=='length':assert len(row['token_ids'])==cfgA['max_tokens']
  counts['input']+=len(row['prompt_ids']);counts['output']+=len(row['token_ids']);counts['limit']+=int(row['finish']=='length')
 assert counts['output']==raw['output_tokens'] and counts['input']==allow['prefill']
 out=dict(physical_layout=True,stage=stage,n=len(seen),counts=counts,sha=z['sha256'],script=hs('src/check_raw.py'),independent=True)
 record('checks/'+stage+'-recomputed.json',out);print(out)
if __name__=='__main__':
 for a in sys.argv[1:]:verify(a)

