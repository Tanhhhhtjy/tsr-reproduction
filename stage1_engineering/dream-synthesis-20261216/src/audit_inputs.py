"""Content-addressed upstream checks. Reads files as bytes or JSON, never loads weights."""
import json,hashlib,math,collections,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1];P=R.parents[1]
pins={
 'disagreement':'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26',
 'supply':'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108',
 'opportunity':'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3',
 'reference-stress':'0399b35bfa3d009f7f71e78cc26dc2607bdf3514e537625527eb6c956275d991',
 'history-read':'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28',
 'menu':'f1d1b656447e7f34804348c7778bb83a2b6182a6d2dd84ce19a183f5fede4bbf',
 'transfer':'45f015a9c587ae67f4c5b2d9c1784e1c1b2cc5551d6c83d8e26f25861cff7408',
 'pair-shift':'e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2'}
prior={'past-matched':'1685d150902ebf14677c5a23fc3e73bc586d184726f1b2998ef35174b4bbc73b','dream-signed':'494a3cb8c5270258d7b12a306e951be7a70fab79748d80c34e301858627cca50','dream-draft':'be22f18671728c2d84dbe35f970d5d77ba8f9ba5018992330a784a35ac693070','dream-check':'e6e06c6052bcf5323fc4ef291da883f8a9785daf756e961862f50e217709557c'}
D=lambda key:(R.parent/('dream-'+key+'-20261216'if key in pins else key+'-20261215'))
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  while b:=f.read(1<<22):h.update(b)
 return h.hexdigest()
def read(path):return json.loads(Path(path).read_bytes())
def load(key,fn='summary'):return read(D(key)/(fn+'.json'))
def emit(name,d):
 p=R/name
 if p.exists():assert read(p)==d,p
 else:p.write_text(json.dumps(d,sort_keys=True,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
def main():
 registry={}
 for name,digest in (pins|prior).items():
  path=D(name);index=path/'SHA256SUMS';assert sha(index)==digest
  seen=set();byte=0
  for line in index.read_text().splitlines():
   h,f=line.split('  ',1);p=path/f
   assert p.resolve().is_relative_to(path) and not p.is_symlink() and p.is_file() and p not in seen
   assert sha(p)==h,(name,f)
   seen.add(p);byte+=p.stat().st_size
  assert path/'summary.json'in seen
  out=load(name);info=dict(study=path.name,index=digest,n=len(seen),bytes=byte,summary=sha(path/'summary.json'),previous=name in prior)
  if name in pins:
   assert not out.get('external_api',out.get('api')) and not out.get('formal_training',out.get('training'))
   assert out.get('protocol',out.get('frozen'))==sha(path/'protocol.json')
   sec=out['gpu_seconds'];ind=load(name,'checks/independent')
   assert any(ind.get(k)==True for k in ['ok','passed','verified'])
   if 'summary'in ind:assert ind['summary']==info['summary']
   if sec:
    b=load(name,'resource-ledger')
    assert math.isclose(b['seconds'],sec,abs_tol=1e-9)
   info.update(gpu_seconds=sec,route=out['route'],verification=sha(path/'checks/independent.json'),report=sha(path/'REPORT.md'),protocol=sha(path/'protocol.json'))
  registry[name]=info;print(name,len(seen),byte,flush=True)
 cost=math.fsum(registry[name]['gpu_seconds'] for name in pins)
 out=dict(n=sum(z['n']for z in registry.values()),n_today=sum(registry[k]['n']for k in pins),raw_bytes=sum(x['bytes']for x in registry.values()),verified=True,inputs=registry,session_seconds=cost,card_hours=cost/3600,training=0,api=0)
 emit('checks/registry.json',out);print(out['n'],cost)
if __name__=='__main__':main()
