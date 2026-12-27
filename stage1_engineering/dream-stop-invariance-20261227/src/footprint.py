"""All three archived DPO token tables, no decoded strings. Never load weights."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from extract import *
import pyarrow as pa
import yaml
X=E/'dream-exposure-20261221';C=E/'dream-bridge-20261221';W=E/'judge-stage1-20261119/rebuild/run'
orig.update({X:'d51f548da309e17b09ff702e775c5ba1598042e3c16e5861b1242a4686ef93f9',C:'ef6d3f17f1651c55ac807b175703b5823278a1a392018566fd18c9f202ecaccf'})
bind(A/'FOOTPRINT.md','975aaa03317091221c0dfa0758b184c18c63c7529b9a26cfc0bb3081c3d5c8ab')
mf=W.parent/'run-files-sha256.json';bind(mf,'ed9897d87870665353022009ee84e545c7b39a437a09f8c8ef934d04ac5448aa')
ms=read(mf)
modes=load(D,'checks/source-render.json')
assert all(z['sampling_params']['max_tokens']=='1024'for z in modes['roles'].values())
for p,h in load(B,'checks/source-locations.json')['previous'].items():bind(P/p,h)
tr=W.parent/'env/lib/python3.10/site-packages/trl/trainer/dpo_trainer.py'
assert str(tr.relative_to(P))in refs
src=tr.read_text()
for s in ['loss_mask = loss_mask[:, : self.args.max_length]','loss_mask = loss_mask[:, 1:].bool()','per_token_logps[~loss_mask] = 0','all_logps = per_token_logps.sum(-1)','torch.zeros_like(prompt_attention_mask), completion_attention_mask','chosen_attention_mask = [torch.ones_like(input_ids) for input_ids in chosen_input_ids]','rejected_attention_mask = [torch.ones_like(input_ids) for input_ids in rejected_input_ids]']:
 assert s in src
schedules=load(X,'checks/prior-order.json')
schedules['Mf1']=load(X,'checks/schedule.json')
cross=load(C,'checks/cross-rows.json');assert len(cross)==5000
pins=load(X,'checks/prior-order-evidence.json')['pins']|load(X,'checks/sealed.json')['inputs']
groups={};files={};stats={}
names=['prompt_input_ids','chosen_input_ids','rejected_input_ids']
for arm,fixed in [('Mf0','7252b18a'),('M1','29190bc1'),('Mf1','1200e6b6')]:
 lis=schedules[arm];t=W/'configs'/(arm+'.yaml');bind(t,ms[str(t.relative_to(W))]);conf=yaml.safe_load(t.read_text())
 assert conf['max_length']==2048 and conf['max_prompt_length']==512 and conf['dataloader_drop_last']
 assert conf['gradient_accumulation_steps']==4 and conf['per_device_train_batch_size']==1
 f,=(W/'cache/ranks/rank-0/json').rglob('cache-'+fixed+'*.arrow')
 name=str(f.relative_to(P));bind(f,pins[name]);files[arm]=name
 with pa.ipc.open_stream(str(f))as rd:
  cols=[rd.schema.get_field_index(n)for n in names]
  assert cols==[3,4,5]
 with pa.ipc.open_stream(str(f),options=pa.ipc.IpcReadOptions(included_fields=cols))as rd:
  arr=rd.read_all()
 assert arr.column_names==names and len(arr)==len(lis) and sorted(t['processed']for t in lis)==list(range(len(arr)))
 groups[arm]=collections.defaultdict(collections.Counter);out=groups[arm];entries=[]
 for nn,z in enumerate(lis):
  j=z['processed']
  plen=len(arr[names[0]][j])
  assert 1<=plen<=513
  pair=[arr[k][j].as_py()for k in names[1:]]
  lens=[len(v)for v in pair]
  if arm=='Mf1':
   assert lens==[z['H_tokens'],z['R_tokens']]
   g='R_'+cross[z['i']]['D1']['s']
  else:
   assert [plen]+lens==z['lengths']
   g='H_'+z['source']
  inside=z['step'] is not None
  assert inside==(nn<len(arr)//32*32)
  if inside:assert z['step']==1+nn//32
  rec=collections.Counter(pairs=1,scored=0,after_eos=0,strict_sides=0,ending_truncated=0,after_both_bounds=0,first_eos_beyond_1024=0,missing_eos=0,header_mismatch=0,early_eos=0,wrong_tail=0,first_outside_cap_pairs=0)
  for one in pair:
   body=one[:2048-plen]
   rec['ending_truncated']+=int(len(body)<len(one))
   rec['scored']+=len(body)
   head=(body[:5]==[27,91,78191,91,397])
   rec['header_mismatch']+=not head
   fmt=body[-3:]==[128001,198,128001];rec['wrong_tail']+=not fmt
   c=body.index(128001)+1 if 128001 in body else len(body)
   rec['missing_eos']+=128001 not in body
   rec['early_eos']+=128001 in body[:-3]
   rec['strict_sides']+=fmt and head and c==len(body)-2
   rec['after_eos']+=len(body)-c
   rec['after_both_bounds']+=len(body)-min(c,5+1024)
   rec['first_eos_beyond_1024']+=c>1029
  rec['first_outside_cap_pairs']+=rec['first_eos_beyond_1024']>0
  rec['strict_pairs']+=rec['strict_sides']==2
  rec['sides']=2
  for key in ['all',*(['steps',g]if inside else['tail'])]:out[key].update(rec)
  entries.append([j,inside,plen,*lens])
 stats[arm]=dict(max_context=max(x[2]+max(x[3:])for x in entries),max_prompt=max(x[2]for x in entries),max_answer=max(max(x[3:])for x in entries),steps=len(lis)//32,bindings=len(entries))
comb={}
for group in ['all','steps','tail']:
 c=collections.Counter()
 for k in groups:c.update(groups[k][group])
 comb[group]=c
out=dict(subsets=groups,combined=comb,archives=files,input_hashes=refs,limits=stats,projected_columns=names,script=digest(Path(__file__)))
print(put('checks/footprint.json',out));print(stats,comb['steps']);print(comb['all'])
for m,v in groups.items():print(m,[(k,c['pairs'],c['strict_pairs'],c['first_eos_beyond_1024'])for k,c in v.items()])
