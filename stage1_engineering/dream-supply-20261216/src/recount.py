"""Independent reader of raw text receipts. Recompute without using the allocation map or coverage implementation."""
import os,sys,json,collections,hashlib,itertools,math,re
from pathlib import Path
import numpy as np
F=Path(__file__).resolve().parents[1];E=F.parent;P=E.parent
J=E/'dream-disagreement-20261216';B=E/'judge-stage1-20261119/rebuild'
def read(k):return json.loads((F/k).read_bytes())
def digest(t):return hashlib.sha256(t.encode() if type(t)==str else t).hexdigest()
def fp(p):return digest((F/p).read_bytes())
def save(p,x):
 if (F/p).exists():assert read(p)==x
 else:(F/p).write_text(json.dumps(x,sort_keys=True,indent=1)+'\n')
def indexed(root,name):
 c=read(root/'checks'/(name+'-pack.json'));by=collections.defaultdict(str)
 assert len(c['teams'])==2
 seats=[k for row in c['teams'] for k in row];assert len(set(seats))==len(seats)
 signed=dict(line.strip().split() for line in (root/'logs'/(name+'-returns.txt')).read_text().strip().splitlines() if line.strip())
 assert sorted(signed)==sorted(seats)
 for side in c['teams']:
  seen=set()
  for seat in side:
   d=root/'review'/seat
   rows=read(d/'packet.json');v=read(d/'votes.json');proof=read(d/'receipt.json')
   assert fp(d/'votes.json')==proof['votes']==signed[seat]==fp(d/'progress.json')
   assert fp(d/'packet.json')==proof['packet']==c['seats'][seat]['sha256']
   assert proof['complete'] and proof['utc']>=c['sealed_utc'] and proof['n']==len(rows)==len(v)
   assert len(set(z['prompt'] for z in rows))==len(rows)
   for z in rows:
    assert set(z)=={'id','prompt','answer'}
    code,reason=v[z['id']];assert code in set('YNUX') and 3<=len(reason.strip())<=220
    key=digest(z['prompt']),digest(z['answer']);assert key not in seen;seen.add(key)
    by[key]+=code
 assert all(len(x)==2 for x in by.values()) and len(by)*2==c['total']
 return dict(by)
def parse(js):
 if len(js)!=1:return None
 ms=re.findall('(?i)\\bScore:\\s*([^\\s]+)',js[0])
 if len(ms)!=1:return None
 x=ms[0].strip('*\x60').rstrip('.,;')
 if re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)',x) and 0<=float(x)<=5:return float(x)
def archive():
 cfg=read('protocol.json')
 assert fp('protocol.json')==read('freeze.json')['sha256']=='994f9a9a8b4fddefa443151e631a15e05857647f6cfda200fba884c430277d4e'
 for path,pin in cfg['pins'].items():assert fp(P/path)==pin
 meta=read(J/'checks/intake.json')
 ix=cfg['ids'];assert set(ix)=={k for k in read(J/'checks/safe.json')['allow'] if meta[k]['panel']=='extension'}
 base=B/'run/data/iter1'
 def index(name):
  a=read(base/f'1_{name}_judgement.json')
  return {i:a[int(i)] for i in ix}
 h,b,n=map(index,['chosen','future','rejected'])
 votes1=indexed(J,'candidate');votes2=indexed(F,'supply')
 assert not set(votes1)&set(votes2)
 packet=read('rows.json');slots=read('checks/slots.json')
 result={};omitted=set();avail=set()
 for i in ix:
  r=meta[i]['R_locked'];q=meta[i]['q']
  t=next(x.strip() for x in n[i]['responses']+h[i]['responses'] if digest(x)==r)
  res={'H':[],'B':[]}
  for side,z in [('H',h[i]),('B',b[i])]:
   assert digest(z['prompt'])==q
   for j,(text,js) in enumerate(zip(z['responses'],z['judgments'],strict=True)):
    code=parse(js);row=slots[i][side][j]
    ok=bool(text.strip()) and code!=None and len(text)<=2500 and text.strip()!=t
    assert row['slot']==j and row['answer']==digest(text) and row['L']==len(text) and row['score']==code and (row['reason']=='eligible')==ok
    key=q,digest(text)
    mark=''
    if ok:
     if key in votes1:mark=votes1[key]
     else:mark=votes2[key];avail.add(key)
     if 'X' in mark:omitted.add(i)
    res[side].append((code,mark,digest(text),digest(text.strip())))
    if i in packet:assert packet[i][side][j].get('votes','')==mark
   assert len(res[side])==7
  if i not in omitted:result[i]=res
 assert avail==set(votes2) and set(packet)==set(result) and set(read('checks/withdrawn.json'))==omitted
 return result,meta
def reform(r):
 # enumerate actual 7-slot index sets. No hypergeometric formula here.
 combos=[]
 for k in (3,4):
  for left in itertools.combinations(range(7),k):
   for right in itertools.combinations(range(7,14),7-k):
    combos.append(sum(1<<j for j in left+right))
 assert len(set(combos))==2450
 cache={}
 def caught(mask):
  if mask not in cache:cache[mask]=sum(bool(m&mask) for m in combos)
  return cache[mask]
 return caught
def check(data,meta):
 u=read('summary.json');assert fp('rows.json')==u['row_hash'] and len(data)==u['n']
 combos=reform(data)
 common=set(read(J/'rows.json'))
 order=sorted(data,key=int);n=len(order)
 gen=np.random.Generator(np.random.PCG64(20261216))
 replicas=gen.integers(0,n,size=(100000,n),dtype=np.int64)
 # Alternative resampling routine: frequency matrix, rather than indexing each column.
 w=np.empty_like(replicas,dtype=np.int16)
 for block in range(0,100000,1000):
  w[block:block+1000]=np.bincount((replicas[block:block+1000]+np.arange(1000)[:,None]*n).ravel(),minlength=1000*n).reshape(1000,n)
 totals=0
 for method in ['primary','score5','one','two','unconfirmed_as_good']:
  result=u['rollup']['summary'][method];a=[]
  for i in order:
   arr=data[i]['H']+data[i]['B']
   def good(z):
    sc,v,_,_=z
    if not v or method=='score5' and sc!=5:return False
    if method=='one':return v[0]=='Y'
    if method=='two':return v[1]=='Y'
    return v!='NN' if method=='unconfirmed_as_good' else v=='YY'
   sel=[good(row) for row in arr]
   old=sum(sel[:7]);tmp=sum(sel[7:])
   mask=sum(int(bit)<<j for j,bit in enumerate(sel))
   m=combos(mask)
   pick=lambda k:next(int(y) for y,x in zip(sel,arr) if x[2]==meta[i]['hashes'][k])
   a.append([2450*int(old>0),2450*int(tmp>0),m,2450*int(old+tmp>0),old,tmp,pick('B'),pick('H')])
  ra=np.asarray(a,dtype=np.int64)
  assert np.array_equal(ra.sum(0),[result['sum'][t] for t in ['H','B','mix','both','h','b','base','history']])
  if method=='primary':
   subset=ra[[j for j,k in enumerate(order) if k in common]]
   assert list(subset.sum(0))==[u['on_common']['sum'][t] for t in ['H','B','mix','both','h','b','base','history']]
  for z,j,k,v in [('mix-H',2,0,2450),('mix-B',2,1,2450),('B-H',1,0,2450),('both-H',3,0,2450),('both-B',3,1,2450),('b-h',5,4,7),('base-history',6,7,1)]:
   table=result['contrasts'][z];dif=ra[:,j]-ra[:,k];assert int(dif.sum())==table['num']
   quant=np.partition(w@dif,[2499,97499])[[2499,97499]]*100/n/v
   assert np.allclose(quant,[table['lower'],table['upper']],rtol=0,atol=1e-12)
   if 'exact' in table:
    a0=sum(dif>0);a1=sum(dif<0);ten=int(a0+a1)
    prob=sum(math.comb(ten,s1) for s1 in range(ten+1) if abs(2*s1-ten)>=abs(int(a0-a1)))/2**ten
    assert table['exact']['two_sided']==prob
   totals+=1
 return dict(n=len(order),distinct_answer_joins=True,paired_intervals=totals,replicates=len(replicas),combinations=2450,source='direct (question, response) joins from archived scores, raw packets, indicators for all 7+7 slots, assignment enumeration, count-matrix bootstrap',ok=True,summary=fp('summary.json'),script=fp('src/recount.py'))
if __name__=='__main__':
 result=check(*archive());save('checks/independent.json',result);print(result)

