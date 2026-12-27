"""Read-only restricted menu for future frozen selections. No automatic model launch."""
from pathlib import Path
import json, hashlib, sys, os
from collections import Counter
D=Path(__file__).resolve().parents[1];E=D.parent
assert not os.environ.get('CUDA_VISIBLE_DEVICES') and __debug__ and sys.flags.isolated
def sha(b):return hashlib.sha256(b).hexdigest()
def archive(group,fp,key):
 m=(E/group/'SHA256SUMS').read_bytes()
 assert sha(m)==fp
 h={str(Path(r[66:])):r[:64]for r in m.decode().splitlines()}
 p=E/group/key;b=p.read_bytes();assert sha(b)==h[key]
 return b
def enc(d):return (json.dumps(d,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
def unique(items):
 if len(items)!=len(dict(items)):raise ValueError('duplicate field')
 return dict(items)
def need(y):
 if not y:raise ValueError('not a single complete in-menu submission')
U='dream-audit-value-20261227'
A='4ad2628757b2c246aa4ef733587c9ec4b4b350f773c5c94698d439d4db8b723b'
order=archive('dream-shortlist-20261227','0b855a12b5f7b1578c3ff38bf10f1cb9f065491e7ead7c479afae6f8dca093dc','checks/order.json')
assert sha(order)=='68781e923758351d62e46f7adc5b0fce88ee89c275c57155ba0bb3bcf149880a'
for code in ['ledger.py','tails.py','assess.py']:archive(U,A,'src/'+code)
sys.path.insert(0,str(E/U/'src'))
import assess as old
cat=old.catalog(old.V)
CAT=sha(enc(cat))
assert CAT=='4300a7cce668d0f07316cbe270aa5b21920c9ae84b8f38860b688a627351cc71'
def build():
 out=[];book=json.loads(order)['rows'];refs={};sizes=Counter()
 for g,c in zip(old.V,cat,strict=True):
  t=book[g['i']];names=t['names']
  assert names==[z['answer']for z in g['items']]
  start=t['start'];rank=t['rank']['body']
  keep=start+[i for i in rank if i not in start][:2]
  assert len(set(keep))==len(keep)==min(4,len(names))
  values=sorted(names[i]for i in keep)
  assert set(values)<=set(c['alternatives'])
  sizes[len(values)]+=1
  out.append({'id':c['id'],'alternatives':values})
  refs[c['id']]=names[rank[0]]
 out.sort(key=lambda g:g['id'])
 assert len(out)==138 and sum(k*v for k,v in sizes.items())==546
 return out,sizes,refs
menu,sizes,control=build()
pin=sha(enc(menu))
bank={c['id']:c['alternatives']for c in menu}
def enter(raw):
 x=json.loads(raw,object_pairs_hook=unique)
 need(isinstance(x,dict)and set(x)=={'menu_sha','selection'}and x['menu_sha']==pin)
 r=x['selection']
 need(isinstance(r,dict)and r.keys()==bank.keys())
 need(all(type(y)is str and y in bank[i] for i,y in r.items()))
 return enc({'catalog_sha':CAT,'selection':r})
def test():
 x={'menu_sha':pin,'selection':control}
 item=enter(enc(x))
 assert old.strict(item).tolist()==[t['controls']['M1_body']for t in old.V]
 ref=old.one(item)
 stats=ref['primary']
 assert stats['single']==54 and stats['positive']==[7,29]and stats['minimum_both']is None
 a=next(r for r in cat if len(r['alternatives'])>4);key=a['id']
 outside=next(h for h in a['alternatives'] if h not in bank[key])
 checks=[enc(dict(x,menu_sha=CAT)),enc({'menu_sha':pin,'selection':dict(list(control.items())[1:])}),
 enc(dict(x,selection=dict(control,extra='A'))),enc(dict(x,selection={**control,key:outside})),enc(dict(x,aux=1)),
 enc(dict(x,selection={**control,key:'0'*64})),enc(dict(x,selection={**control,key:0})),
 b'{"selection":{},'+enc(x)[1:],enc(dict(x,selection=[])),enc([x])]
 for b in checks:
  try:enter(b)
  except ValueError:continue
  raise AssertionError('Invalid submission accepted')
 print(json.dumps(dict(verified=True,n=len(menu),menu_sha=pin,sizes=sizes,ids=sum(len(v)for v in bank.values()),
   catalog_sha=CAT,order_sha=sha(order),bad_inputs=len(checks),positive=stats['positive'],s=stats['single'],engine='existing assessor only',code=sha(Path(__file__).read_bytes())),sort_keys=True))
if __name__=='__main__':
 args=sys.argv[1:]
 if args==['--self-test']:test()
 elif args==['--menu']:sys.stdout.buffer.write(enc(menu))
 elif args==['--verify']:print(sha(enter(sys.stdin.buffer.read())))
 elif args==['--evaluate']:sys.stdout.buffer.write(enc(old.one(enter(sys.stdin.buffer.read()))))
 else:raise SystemExit('Use --menu, --self-test, --verify or --evaluate')
