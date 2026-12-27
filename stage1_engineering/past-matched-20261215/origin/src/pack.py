import sys,os,secrets,hmac,hashlib,datetime
from pathlib import Path
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S.parent/'src'))
from select_pool import R,P,E,get,pin,store,sha,archive
sys.path.insert(0,str(E/'judge-self-loop-20261214/run/bin'))
from lex import lexical
cases={v['idx']:v['verdict'] for v in get(R/'standalone/rows.json') if v['arm']=='g' and v['group']=='fixed' and not v['risk'] and v['verdict'] in ['yes','no']}
assert len(cases)==33 and list(cases.values()).count('no')==18
old=get(R/'private/texts.json'); banned=set(get(R/'checks/screen.json')['prior_risk_hashes'])
for j in get(R/'results.json')['risk']:banned.update(map(sha,old[str(j)].values()))
for v in get(R/'standalone/checks/restricted-hashes.json').values():banned.update([v['original'],v['question'],*v['candidate_hashes']])
fd=archive/'ours/x/pipeline_data/iter1'
data={};rows={i:{'g':[old[i]['g'],{}]} for i in cases}
inputs=get(R/'standalone/checks/next-supply.json')['inputs']
for n,d in inputs.items():
 p=fd/('1_'+n+'_judgement.json');assert pin(p)==d
 a=get(p)
 for i in cases:
  if cases[i]=='yes':continue
  assert a[int(i)]['prompt']==old[i]['q']
  for pos,t in enumerate(a[int(i)]['responses']):
   if 0<len(t)<=2500 and t.strip() and t.strip()!=old[i]['g'].strip():
    c=sha(i+'::'+t.strip());rows[i].setdefault(c,[t,{}])[1].setdefault(n,[]).append(pos)
assert sum(map(len,rows.values()))==238
denied=[]
for i,rr in rows.items():
 for c,(t,src) in rr.items():
  q=old[i]['q']
  if lexical(q,t)['denied'] or {sha(q),sha(t)}&banned:denied.append((i,c))
  data[i,c]=dict(prompt=q,answer=t)
store(S/'checks/screen.json',dict(denied=denied,items=len(data),lex=pin(E/'judge-self-loop-20261214/run/bin/lex.py'),prior=len(banned)))
assert not denied,len(denied)
store(S/'checks/index.json',{i:{c:dict(text=sha(t),source=src) for c,(t,src) in rr.items()} for i,rr in rows.items()})
p=S/'private/key'
if not p.exists():
 with p.open('xb') as f:f.write(secrets.token_bytes(32))
s=p.read_bytes()
def mix(t):return hmac.new(s,t.encode(),hashlib.sha256).hexdigest()
names='red blue lime plum aqua gold opal amber'.split();m={k:{} for k in names}
for b in (0,1):
 seq=[(i,c) for i in sorted(rows,key=lambda x:mix(str(b)+x)) for c in sorted(rows[i],key=lambda x:mix('c'+str(b)+i+x))]
 for num,(i,c) in enumerate(seq):
  seat=names[b*4+num%4];m[seat][mix(seat+i+c)[:24]]=[i,c]
pack={}
for k,v in m.items():
 D=S/'review'/k;D.mkdir(exist_ok=True)
 store(D/'packet.json',[dict(id=u,**data[tuple(v[u])]) for u in sorted(v,key=lambda u:mix('order'+u))])
 pack[k]=dict(n=len(v),sha256=pin(D/'packet.json'));store(D/'binding.json',pack[k])
assert all(sum(list(k) in v.values() for v in m.values())==2 for k in data)
store(S/'private/map.json',m)
store(S/'protocol.json',dict(state='FROZEN',decision=pin(P/'analysis/past-matched-20261215/ORIGIN.md'),inputs=inputs,panels=[names[:4],names[4:]],packets=pack,method='exploratory only. 8 isolated same-family AI reviewers; primary: original NN replicated and at least one identical replacement YY. X removes whole question; no substitutions.',files={k:pin(R/k) for k in ['standalone/rows.json','origin/src/pack.py','origin/src/reader.py','origin/review/HOW.md','origin/review/RUBRIC.md','origin/private/map.json','origin/checks/index.json','origin/checks/screen.json']}))
if not (S/'freeze.json').exists():store(S/'freeze.json',dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),sha256=pin(S/'protocol.json')))
print(get(S/'freeze.json'),{n:v['n'] for n,v in pack.items()})
