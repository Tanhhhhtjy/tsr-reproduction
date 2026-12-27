"""Read-only inputs and reproducible pins for a tie diagnostic. Never emits text."""
import os,sys,json,hashlib,time,datetime
from pathlib import Path
from collections import Counter,defaultdict
R=Path(__file__).resolve().parents[1]
E=R.parent
P=E.parent
A=P/'analysis'/R.name
S=E/'judge-stage1-20261119'
B=S/'rebuild'
M=B/'run/models/M1'
def root(x):return E/('dream-'+x+'-20261216')
T,G,F,H,O=map(root,['disagreement','supply','fresh','history-read','opportunity'])
C,V,K=E/'dream-claim-20261221',E/'dream-peer-20261218',E/'dream-exposure-20261221'
pins={T:'9821d0d0a5caf592b2bc191c7a65831ddf0686308a76be20719ee4b9d0776d26',G:'0ed2eed5bd38c4b1b7ce327a67bb5b295250b746aa9193bd517b888181edd108',F:'b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa',H:'801952f529fc63073cbcebb93b227d6299506af5720789226a316753c4523c28',O:'9e727c7896da7ee17b6061b5044ed86fc3bacb505fa8a612033279703c2561d3',C:'482b66a2cc66737f581ef805dbf5ef7449405bb2ef37a2abffc3fb4c8c0889b6',V:'29b6adad014a39ab17ffcc124d2c4b386df24daf94f2600e3a0da97ea78360d9',K:'d51f548da309e17b09ff702e775c5ba1598042e3c16e5861b1242a4686ef93f9'}
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b.encode() if isinstance(b,str) else b).hexdigest()
def hfile(path):
 with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(f.read()).hexdigest()
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def write(path,v,once=True,pretty=True):
 dest=R/path
 data=(json.dumps(v,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=1) if pretty else canon(v))+'\n'
 if once and dest.exists():
  assert dest.read_bytes()==data.encode(),str(dest);return sha(data)
 temp=dest.with_name('.'+dest.name+'.'+str(os.getpid())+'.tmp')
 with temp.open('x',encoding='utf8') as f:f.write(data)
 temp.replace(dest)
 return sha(data)
def read(p):return json.loads(Path(p).read_bytes())
def local(s):return read(R/s)
def rel(p):return str(p.relative_to(P))
files={};used={}
def archive(d,n):
 if not d in files:
  p=d/'SHA256SUMS';assert hfile(p)==pins[d]
  used[rel(p)]=pins[d]
  files[d]={str(Path(v[66:])):v[:64] for v in p.read_text().splitlines() if v.strip()}
 p=d/n;buf=p.read_bytes()
 assert sha(buf)==files[d][n],str(p)
 used[rel(p)]=sha(buf)
 return json.loads(buf)
def source():
 '''Only old safety-admitted, separately rated responses. No D2 or held-out labels.'''
 panel=archive(V,'checks/joined.json')
 marks=archive(V,'checks/marks.json')
 assert len(panel)==len(marks)==1058
 raw={}; pools={};roles={}
 for t in marks:
  if t['arm'] in ['old_h','fresh_h']:
   raw[t['root']]=t
 assert len(raw)==599
 for r in panel:
  if r['arm'] not in ['old_h','fresh_h']:continue
  i=r['root'];m=raw[i]
  assert {**{k:r[k] for k in m if k!='top'},'top':[{k:x for k,x in t.items() if k!='grade'} for t in r['top']]}==m
  assert all(v['slot']==s for v,s in zip(m['top'],sorted({t['slot'] for t in m['top']})))
  assert len(r['top'])==r['k']==len({v['key'] for v in r['top']})
  pools[i]=r
 assert len(set(r['q'] for r in pools.values()))==599
 old=archive(H,'inputs/mapping.json');screen=archive(H,'checks/screen.json')
 meta=archive(T,'checks/intake.json');safe=set(archive(T,'checks/safe.json')['allow'])
 oldtext=archive(T,'private/initial.json');other=archive(G,'private/new.json')
 slots=archive(G,'checks/slots.json')
 no=set(archive(G,'checks/withdrawn.json'))|set(archive(O,'checks/withdrawn.json'))
 oldvotes=archive(G,'rows.json')
 elig={i for i in safe if meta[i]['panel']=='extension'}-no
 assert elig==set(old)==set(oldvotes)==set(slots)-no and len(elig)==140
 texts={}
 for i in sorted(elig):
  u=oldtext[i];q=u['q'];r=pools[i]
  assert r['arm']=='old_h' and r['q']==sha(q)==old[i]['prompt']==meta[i]['q']
  assert sha(u['H'])==r['top'][0]['key']==old[i]['selectedH']
  vv=dict((t['answer'],t['votes']) for t in oldvotes[i]['H'] if t['reason']=='eligible')
  candidates=[]
  for s in slots[i]['H']:
   if s['reason']!='eligible':continue
   k=s['answer']
   if s['prior_key']:a=u[s['prior_key']]
   else:
    z=other[i][k];assert z['prompt']==q;a=z['answer']
   assert k==sha(a) and s['L']==len(a)<=2500 and sha(a.strip())==s['normalized']
   if s['score']==5 and a.strip() not in candidates:
    ok=screen[i+'/'+k];assert not ok['denied'] and not ok['historical']
    v=r['top'][len(candidates)]
    assert (v['key'],v['hash'],v['chars'],v['slot'])==(k,k,len(a),s['slot'])
    assert v['grade']=={'YY':'Y','NN':'N'}.get(vv[k],'U')
    texts[i,k]=(q,a);candidates.append(a.strip())
  assert r['maximum']==5 and len(candidates)==r['k']
  roles[i]='old' if not old[i]['early_match'] else 'exposed'
 banned=set(archive(F,'checks/ballots.json')['all_risk'])
 fresh={t['id']:t['q'] for t in archive(F,'inputs/questions.json') if t['id'] not in banned}
 assert len(fresh)==459 and set(pools)-set(elig)==set(fresh)
 fl=defaultdict(list)
 for t in archive(F,'run/slots.json'):
  if t['root'] in fresh and t['arm']=='h': fl[t['root']].append(t)
 fv=archive(F,'run/votes.json');walk=archive(F,'run/walk.json')['visited']
 fo=archive(F,'run/order.json')
 ft={x['id']:x for x in archive(F,'inputs/judge.json') if x['root'] in fresh}
 fs={x['key']:x for x in archive(F,'run/scores.json') if x['root'] in fresh}
 for i,q in fresh.items():
  r=pools[i];assert r['arm']=='fresh_h' and r['q']==sha(q)
  assert len(fl[i])==7
  seen=set();idx=0
  for s in sorted(fl[i],key=lambda x:x['slot']):
   if s['excluded'] is not None:continue
   k=s['key'];a=ft[k]['answer']
   assert ft[k]['root']==fs[k]['root']==i and ft[k]['q']==q
   assert k==sha(i+'\0'+a.strip()) and s['chars']==len(a)<=2500 and s['sha']==sha(a)
   if fs[k]['score']==5 and a.strip() not in seen:
    seen.add(a.strip());v=r['top'][idx];idx+=1
    assert (v['key'],v['hash'],v['chars'],v['slot'])==(k,sha(a),len(a),s['slot'])
    y=fv.get(k)
    assert v['grade']==({'YY':'Y','NN':'N'}.get(''.join(y),'U') if y else 'unread')
    texts[i,k]=(q,a)
  assert r['k']==idx and ((r['maximum']==5 and r['top'][0]['key']==fo[i]['h']['first']) or (idx==0 and r['maximum'] is None))
  assert not set(walk[i]['h'])-set(fo[i]['h']['order'])
  roles[i]='fresh'
 return pools,texts,roles
def eligible_candidates(pools,roles):
 # True only on contests where at least one primary strict label can change,
 # or where a fresh, already observed Y vs N contrast exists.
 for i,r in sorted(pools.items()):
  grades={v['grade'] for v in r['top']}
  if (roles[i]=='old' and len(grades)>1) or (roles[i]=='fresh' and {'Y','N'}<=grades):
   for t in r['top']:
    if roles[i]=='old' or t['grade'] in ['Y','N']: yield i,t['key']

