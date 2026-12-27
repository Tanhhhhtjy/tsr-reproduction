"""Counterbalance and identity audit. Never opens any vote."""
from pathlib import Path
import json,hashlib,collections,os
R=Path(__file__).resolve().parents[1];P=R.parents[1]
get=lambda p:json.loads(p.read_bytes())
sig=lambda x:hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest()
pin=lambda p:sig(p.read_bytes())
def save(f,d):
 s=json.dumps(d,sort_keys=True,indent=1,ensure_ascii=False)+'\n'
 if f.exists():assert f.read_text()==s
 else:f.write_text(s)
def check():
 freeze=get(R/'freeze.json');prot=get(R/'protocol.json')
 assert freeze['protocol']==pin(R/'protocol.json')=='64ff7aff9cc5ad837406a4270768a976c4bfbbbb7c2185ced10348b51e1e9e1f'
 assert prot['science']==pin(P/'analysis/past-blind-20261215/DECISION.md')
 for f,h in prot['bindings'].items():assert pin(R/f)==h
 assert pin(R/'private/map.json')==prot['map']
 src=R.parent/'past-endpoints-20261215/row-hashes.json';assert pin(src)==prot['source']
 original={str(x['idx']):x for x in get(src) if x['chain']=='ours' and x['tag']=='4o' and x['obs']['P0']['source']=='0' and not x['obs']['P1']['reading']['identical']}
 assert len(original)==50
 maps=get(R/'private/map.json');assert set(maps)==set(prot['packets']) and len(maps)==4
 unique=set(); pairs=collections.defaultdict(list); z={}
 for seat,meta in prot['packets'].items():
  folder=R/'review'/seat
  packet=folder/'packet.json';m=maps[seat]
  assert pin(packet)==meta['sha256'] and meta==get(folder/'binding.json')
  q=get(packet)
  assert len(q)==meta['n']==len(m)==50 and {r['id'] for r in q}==set(m)
  assert {o['i'] for o in m.values()}==set(original)
  assert set(m).isdisjoint(unique);unique.update(m)
  for r in q:
   assert set(r)=={'id','question','left','right'}
   inf=m[r['id']];idx=inf['i'];opp=inf['opp'];ref=original[idx]
   assert sig(r['question'])==ref['question']
   positive=r[inf['chosen']];negative=r['right' if inf['chosen']=='left' else 'left']
   assert len(positive)==ref['L'] and sig(positive.strip())==ref['positive']
   assert len(positive)-len(negative)==ref['obs'][opp]['dL'] and sig(negative.strip())==ref['obs'][opp]['negative']
   assert sig(positive.strip())!=sig(negative.strip())
   pairs[idx,opp].append((inf['stream'],inf['chosen'],sig(r['left']),sig(r['right'])))
  assert sum(o['opp']=='P0' for o in m.values())==25
  z[seat]=dict(n=len(q),hash=pin(packet),unique_questions=len(set(o['question'] for o in q)),balanced_sources=True)
 for idx in original:
  for name in ['P0','P1']:
   (a,b,c,d),(u,v,w,x)=pairs[idx,name]
   assert a!=u and b!=v and c==x and d==w
 assert len(pairs)==100 and len(unique)==200
 return dict(passed=True,n_questions=50,n_pairs=100,n_presentations=200,swaps_verified=100,single_exposure=True,blind_fields=True,bindings=z,script=pin(Path(__file__)),protocol=freeze['protocol'])
if __name__=='__main__':
 os.umask(0o077)
 a=check();save(R/'checks/packs.json',a);print('packed and independently checked',a['n_presentations'])

