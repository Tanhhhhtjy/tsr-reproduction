"""Independent reconstruction from the archived frozen training pairs; no use of inference helpers."""
import json,sys,hashlib,collections,math,unicodedata,os,re
from pathlib import Path
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;B=E/'judge-stage1-20261119/rebuild';M=B/'run/models'
def data(f):return json.loads((R/f).read_bytes())
def h(v):return hashlib.sha256(v.encode() if isinstance(v,str) else v).hexdigest()
def hs(f):
 m=hashlib.sha256()
 with (R/f).open('rb') as r:
  for b in iter(lambda:r.read(1<<23),b''):m.update(b)
 return m.hexdigest()
def record(p,x):
 path=R/p
 if path.exists():assert data(p)==x
 else:path.write_text(json.dumps(x,sort_keys=True,indent=1)+'\n')
cfg=data('protocol.json');pin=hs('protocol.json')
assert pin=='61deb896db3c77d132b19bcb51be4150445c39f05a7dd14f2ec6093a0065c1e7'==data('freeze.json')['sha256']
def sample():
 for ledger in [cfg['pins'],data('checks/origins.json')]:
  for k,v in ledger.items():assert hs(P/k)==v
 w=data(P/'tsr-diag-20261109/out/ours_sample.json')
 ix=set(w['S300']);subset=set(map(int,data(E/'dream-check-20261215/inputs/frame.json')))
 rows=data('private/initial.json');meta=data('checks/intake.json')
 assert set(map(int,meta))==ix and len(subset)==57
 def pool(which):
  raw=data(B/'run/data/iter1'/('1_'+which+'_judgement.json'))
  def pairs(i):
   r=raw[i];a=[]
   assert h(r['prompt'])==meta[str(i)]['q']
   for j,(t,js) in enumerate(zip(r['responses'],r['judgments'],strict=True)):
    if len(js)!=1:continue
    z=re.findall(r'\bscore:\s*([^\s]+)',js[0],re.I)
    if len(z)!=1:continue
    s=z[0].strip('*\x60').rstrip('.,;')
    if re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)',s) and 0<=float(s)<=5:a.append((float(s),t,j))
   return a
  return {i:pairs(i) for i in ix}
 now=past=fut=None
 now,past,fut=map(pool,['chosen','rejected','future'])
 def lookup(rel):
  return {(t['prompt'],t['chosen'][-1]['content'],t['rejected'][-1]['content']) for t in map(json.loads,(B/'run/data'/rel/'train.json').read_bytes().splitlines())}
 first=lookup('iter1/D1');second=lookup('iter1_future_tie_charcap_distinct/D2')
 selected={};s_slots=0
 for i in sorted(ix):
  a=meta[str(i)];ixs=str(i)
  if i in w['S100'] and i not in subset:assert a['status']=='outside_locked_57';continue
  if a['status']=='prior_safety':
   assert h(data(E/'past-matched-20261215/private/texts.json').get(ixs,{}).get('q','')) in set(data('private/deny.json')) or ixs in data(E/'past-matched-20261215/standalone/checks/restricted-hashes.json') or i in data(E/'past-matched-20261215/results.json')['risk']
   continue
  assert not a['near']
  neg=now[i]+past[i];low=min(z[0] for z in neg)
  neg0=[t for s,t,j in now[i] if s==low] or [t for s,t,j in past[i] if s==low]
  def take(xs):
   if not xs or low>=max(z[0] for z in xs):return
   top=max(z[0] for z in xs)
   return next(((t,b,s) for s,t,j in xs if len(t)<=2500 and s==top for b in neg0 if t.strip()!=b.strip()),None)
  i1=take(now[i]);i2=take(fut[i])
  if not (i1 and i2 and i1[2]==i2[2]==5 and i1[0].strip()!=i2[0].strip()):
   assert ixs not in rows;continue
  assert a['status']=='pending_safety' and i1[1]==i2[1]
  c=rows[ixs];q=c['q'];r=i1[1]
  assert h(q)==a['q'] and c['H']==i1[0] and c['B']==i2[0] and h(r)==a['R_locked']
  assert (q,c['H'],r) in first and (q,c['B'],r) in second
  if a['R_markup']:assert 'R' not in c and re.search(r'<<<|>>>|<\||\|>',r)
  else:assert c['R']==r
  spare=next(((t,j) for s,t,j in fut[i] if s==5 and 0<len(t)<=2500 and t.strip() and t.strip() not in {c['B'].strip(),c['H'].strip(),r.strip()}),(None,None))
  assert spare==(c.get('S'),a['S_slot'])
  s_slots+=int(spare[0]!=None)
  selected[ixs]=a['panel']
 assert set(selected)==set(rows) and {int(k) for k in selected if selected[k]=='old'}==subset
 return dict(verified_source_count=len(selected),set_counts=collections.Counter(selected.values()),with_S=s_slots,marker_withheld=sum('R' not in x for x in rows.values()),fixed_rejected=True,source_overlap='all D1 examples used to train Mf1')
def mech():
 idx=data('inputs/mechanical.json');tests=collections.Counter()
 for i,v in idx.items():
  q=v['q'];typ=i[2]
  if typ in ('n','t') and q.startswith('What'):
   a,op,b=re.match(r'What is (\d+) ([+-]) (\d+)',q).groups()
   truth=int(a)+(1 if op=='+' else -1)*int(b)
   ok=[k for k in 'BH' if int(re.search(r'\d+',v[k])[0])==truth]
  elif typ=='r':
   target='gold' if 'package is open.' in q else 'blue'
   ok=[k for k in 'BH' if target in v[k]]
  else:
   ok=[k for k in 'BH' if v[k].lower().strip('.')=='blue']
  assert v['correct']==(ok[0] if len(ok)==1 else None) and len(ok) in (1,2)
  tests[str(v['correct'])]+=1
 assert tests=={'B':12,'H':12,'None':12}
 return tests
if __name__=='__main__':
 z=dict(population=sample(),fixtures=mech(),protocol=pin,verifier=hs('src/verify_inputs.py'))
 print(z);record('checks/rederive.json',z)

