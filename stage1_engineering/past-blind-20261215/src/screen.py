"""Exact binding to the three historic texts, no network, no model."""
from pathlib import Path
import os, json,hashlib,sys,collections
R=Path(__file__).resolve().parents[1]; E=R.parent; P=E.parent
old=E/'past-endpoints-20261215'
src=P/'tsr-collab-qst137-20261108/ours/x/pipeline_data/iter1'
load=lambda p:json.loads(p.read_bytes())
h=lambda s:hashlib.sha256(s.encode() if type(s)==str else s).hexdigest()
pin=lambda p:h(p.read_bytes())
def put(f,a):
 if f.exists():assert load(f)==a;return
 with f.open('x') as fo:json.dump(a,fo,indent=1,sort_keys=True,ensure_ascii=False);fo.write('\n')
def build():
 assert pin(old/'SHA256SUMS')=='4c7653ff0d6074d704af7f07355d3a441cadfa7495a0d2888c9ce7fac17469c9'
 for l in (old/'SHA256SUMS').read_text().splitlines():
  v,f=l.split();assert pin(old/f)==v
 pins=load(old/'checks/bindings.json')['documents']
 for f in ['1_rejected_judgement.json','1_chosen_judgement.json','D2/train.json']:
  assert pin(src/f)==pins[str((src/f).relative_to(P))]
 d2=[json.loads(s) for s in (src/'D2/train.json').read_text().splitlines() if s.strip()]
 curr=load(src/'1_chosen_judgement.json')
 data={}
 for row in load(old/'row-hashes.json'):
  if row['chain']!='ours' or row['tag']!='4o' or row['obs']['P0']['source']!='0':continue
  i=row['idx'];q=d2[i]['prompt'];assert h(q)==row['question'] and q==curr[i]['prompt']
  get=lambda k:next(t['content'] for t in d2[i][k][::-1] if t['role']=='assistant')
  g=get('chosen');a=get('rejected')
  b=next(z for z in curr[i]['responses'] if h(z.strip())==row['obs']['P1']['negative'] and len(g)-len(z)==row['obs']['P1']['dL'])
  assert h(g.strip())==row['positive'] and h(a.strip())==row['obs']['P0']['negative']
  if len(set(x.strip() for x in [g,a,b]))<3:assert i==776;continue
  data[str(i)]={'question':q,'chosen':g,'P0':a,'P1':b}
 assert len(data)==len(set(x['question'] for x in data.values()))==50
 return data
if __name__=='__main__':
 os.umask(0o077)
 sys.path.insert(0,str(E/'judge-self-loop-20261214/run/bin'))
 from lex import lexical
 data=build();screen={};dropped=[];z=collections.Counter()
 for i,m in data.items():
  for k in ['chosen','P0','P1']:
   x=lexical(m['question'],m[k]);screen.setdefault(i,{})[k]=x
   for j,u in x.items():z[j]+=bool(u)
  if any(u['denied'] for u in screen[i].values()):dropped.append(i)
 put(R/'checks/screen.json',dict(denied=dropped,counts=z,screen=screen,source=pin(old/'row-hashes.json'),sha=pin(Path(__file__))))
 print('counts',z,'blocked',dropped)
 for i,y in screen.items():
  if any(any(r.values()) for r in y.values()):
   print(i,{k:([s[:2] for s in v['topic']],bool(v['refusal']),v['denied']) for k,v in y.items() if any(v.values())})

