import pathlib,sys,ast
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
def audit():
 plan();check_assets()
 f,n=(read(f'inputs/{s}.json')for s in 'FN')
 t=read('private/controls.json')
 co=collections.Counter()
 idx=sorted(n,key=lambda u:(len(n[u]['pre']),u))[0]
 for k,x in t.items():
  for h in (0,1):
   for i in (0,1):
    full=x['full'][h][i];mask=x['null'][h][i]
    raw=f[full];gap=n[mask];a,b=gap['gap']
    assert gap==dict(pre=raw['pre'][:a]+raw['pre'][b:],gap=[a,b],tail=raw['tail'])
    assert digest(canon(gap))==mask
    assert digest(canon([raw['pre']+z for z in raw['tail']]))==full
    if mask==idx:assignment=dict(full=full,null=mask)
    co[x['kind']]+=1
 assert set(co.values())=={64}
 save('inputs/null-check.json',assignment)
 print('witness and layouts',co,flush=True)
 for file,(h,sz,stamp)in check_assets()['files'].items():
  if file.endswith('.safetensors'):
   bind(P/file,h);print('weights',Path(file).name,h[:10],flush=True)
 save('checks/sha-assets.json',dict(assets=pins,verified=True))
if __name__=='__main__':audit()
