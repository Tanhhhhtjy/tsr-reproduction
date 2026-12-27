"""Independent mask and population checks. Read two integer columns, no text columns."""
import os,sys,hashlib,math,json,collections
from pathlib import Path
import numpy as np
import pyarrow as pa
P=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P/'src'))
from boundary_mask import effective_targets as keep
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
rd=lambda path:json.loads((P/path).read_bytes())
h=lambda path:hashlib.sha256((P/path).read_bytes()).hexdigest()
S=rd('checks/footprint.json');E=P.parent;W=E.parent;X=E/'dream-exposure-20261221/checks'
assert S['script']==h('src/footprint.py')
for k,d in S['input_hashes'].items():assert h(W/k)==d
Z=128001
def eq(tokens,mask,attn,expected,**kwargs):
 assert keep(tokens,mask,attn,**kwargs)==list(map(bool,expected))
eq([Z,3,4,Z,198,Z,Z],[0,1,1,1,1,1,0],[1,1,1,1,1,1,0],[0,1,1,1,0,0,0])
eq([Z,3,4,Z,Z],[0,1,1,0,0],[1,1,1,0,0],[0,1,1,0,0])
eq([Z,3,4,6],[0,1,1,1],[1,1,1,1],[0,1,1,1])
eq([Z,Z,3,Z],[0,1,1,1],[1]*4,[0,1,0,0])
eq([Z,4,3,Z],[0,1,1,1],[1]*4,[0,1,1,0],assistant_head=1,generation_limit=1)
eq([Z,Z,1,1],[0,0,0,0],[0,0,1,1],[0,0,0,0])
for args in [([Z,3],[0,1],[1]),([Z,3],[1,1],[1,1]),([Z,3,4,5],[0,1,0,1],[1]*4),([2,3],[0,2],[1,1])]:
 try:keep(*args);raise AssertionError
 except ValueError:pass
kinds=rd(X/'prior-order.json')
kinds['Mf1']=rd(X/'schedule.json')
cross=rd(E/'dream-bridge-20261221/checks/cross-rows.json')
archive=rd(E/'dream-pair-shift-20261216/inputs/layouts.json')
anchor=rd(E/'dream-pair-shift-20261216/inputs/mapping.json')
index={v['raw_index_zero_based']:s for s,v in anchor.items()}
census={};matched=set();samples=0;extra=0
for m,n in [('Mf0',131),('M1',144),('Mf1',123)]:
 pairs=kinds[m]
 bypos={r['processed']:r for r in pairs}
 cnt=collections.defaultdict(collections.Counter)
 with pa.ipc.open_stream(str(W/S['archives'][m]),options=pa.ipc.IpcReadOptions(included_fields=[4,5])) as rr:
  assert rr.schema.names==['chosen_input_ids','rejected_input_ids']
  j=-1
  for block in rr:
   for xa,xb in zip(block.column(0),block.column(1),strict=True):
    j+=1;row=bypos[j]
    grp=['all']
    if row['step'] is None:grp+=['tail']
    else:grp+=['steps','H_'+row['source']if m!='Mf1'else 'R_'+cross[row['i']]['D1']['s']]
    ctr=collections.Counter()
    key=index.get(row['j'])if m=='Mf1'else None
    for v,role in [(xa,'H'),(xb,'R')]:
     vv=v.as_py()
     assert vv[:5]==[27,91,78191,91,397] and vv[-3:]==[Z,198,Z] and vv.count(Z)==2
     if key:
      assert row['step']and key not in matched
      cand,=[r for r in archive[key]['candidates']if r['answer']==anchor[key][role]]
      assert cand['suffix']==vv
     # Shift label coordinates by one, including a prompt containing an EOS and padded EOS.
     keep0=[0,0]+[1]*len(vv)+[0];valid=[1]*(len(vv)+2)+[0];ids=[99,Z]+vv+[Z]
     end=keep(ids,keep0,valid)[1:]
     assert len(end)==len(ids)-1 and end[-4:]==[True,False,False,False]
     assert [w for w,k in zip(ids[1:],end)if k]==vv[:-2]
     ncap=keep(ids,keep0,valid,assistant_head=5,generation_limit=1024)[1:]
     ctr.update(dict(sides=1,strict_sides=1,scored=sum(keep0),after_eos=sum(keep0)-sum(end),
        after_both_bounds=sum(keep0)-sum(ncap),first_eos_beyond_1024=int(end!=ncap)))
    if key:matched.add(key)
    ctr.update(dict(pairs=1,strict_pairs=1,first_outside_cap_pairs=int(ctr['first_eos_beyond_1024']>0)))
    for g in grp:cnt[g].update(ctr)
  assert j+1==len(pairs) and n*32==cnt['steps']['pairs']
 assert cnt.keys()==S['subsets'][m].keys()
 for g,v in cnt.items():assert v==collections.Counter(S['subsets'][m][g])
 assert S['limits'][m]['max_context']<=2048
 census[m]=cnt
assert len(matched)==139
for k in ['steps','all','tail']:
 v=sum((j[k]for j in census.values()),collections.Counter())
 assert v==collections.Counter(S['combined'][k])
a=S['combined']['steps']
out=dict(verified=True,mask_fixtures=10,joined_to_actual_arrow_columns=len(matched)*2,covered_sources_in_reconstructed_steps=len(matched),steps_pairs=a['pairs'],counted_after_first=a['after_eos'],fraction=a['after_eos']/a['scored'],num_masked_without_changing_first_stop=2*a['sides'],totals=S['combined'],code=h('src/verify_footprint.py'),mask=h('src/boundary_mask.py'),raw=h('checks/footprint.json'))
t=P/'checks/independent-footprint.json';b=(json.dumps(out,indent=1,sort_keys=True)+'\n').encode()
if t.exists():assert t.read_bytes()==b
else:
 assert not (P/'SHA256SUMS').exists()
 with t.open('xb')as f:f.write(b)
print('PASS',len(matched),a['pairs'],a['after_eos'],out['fraction'],h(t))
