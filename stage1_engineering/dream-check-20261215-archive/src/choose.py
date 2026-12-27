from pathlib import Path
import re,sys,hashlib,json,os
from fractions import Fraction
R=Path(__file__).resolve().parents[1];E=R.parent;D=E/'dream-draft-20261215';T=E/'future-tie-audit-20261215';O=T/'options';X=E/'dream-check-20261215'
os.umask(0o077)
def get(p):return json.loads(p.read_bytes())
def h(x):return hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest()
def save(p,v):
 if p.exists():assert get(p)==v
 else:p.write_text(json.dumps(v,indent=1,sort_keys=True)+'\n')
def words(t):
 x=re.findall('[A-Za-z0-9]+',t.casefold());return set(zip(x,x[1:]))
def dice(q,A,c):
 a=words(A)-words(q);b=words(c)-words(q)
 return Fraction(2*len(a&b),len(a)+len(b) or 1)
def data():
 assert h((D/'SHA256SUMS').read_bytes())=='be22f18671728c2d84dbe35f970d5d77ba8f9ba5018992330a784a35ac693070'
 assert h((X/'inputs/frame.json').read_bytes())==get(X/'protocol.json')['pins'][str((X/'inputs/frame.json').relative_to(E.parent))]
 assert h((E.parent/'analysis'/X.name/'ARCHIVE_PLAN.md').read_bytes())==(R/'checks/plan.sha256').read_text().split()[0]
 frame=get(X/'inputs/frame.json');old=get(D/'private/frame.json')
 assert len(frame)==57 and set(frame).isdisjoint(get(D/'checks/restricted.json'))
 historic={i:old[i] for i in frame}
 refs={x['id']:x['text'] for x in get(D/'raw/base.json')['rows'] if x['slot']=='A' and x['id'] in frame}
 assert set(refs)==set(frame)
 slots=get(O/'checks/slots.json');maps=get(O/'private/map.json');opt={}
 for seat in get(O/'protocol.json')['teams'][0]:
  for v in get(O/'review'/seat/'packet.json'):
   i,k=maps[seat][v['id']]
   if i not in frame:continue
   assert slots[k]['sha256']==h(v['answer']) and slots[k]['idx']==i and v['prompt']==frame[i]['q']
   opt.setdefault(i,{})[k]=v['answer']
 # Include even those rows with no other option.
 for i in get(O/'checks/bounds.json')['rows']:
  if i in frame:opt.setdefault(i,{})
 assert len(opt)==33
 return historic,refs,slots,opt
if __name__=='__main__':
 old,refs,slots,opt=data();d={}
 for i in old:
  x=old[i];q=x['q'];a=refs[i]
  base={'D2':x['B'],'D1':x['C']}
  rank={'D2':(0,x['B_slot']),'D1':(1,x['C_slot'])}
  for k,t in opt.get(i,{}).items():
   base[k]=t
   rank[k]=min((int(side!='future'),j) for side,js in slots[k]['slots'].items() for j in js)
  assert len(set(t.strip() for t in base.values()))==len(base)
  z={k:dice(q,a,t) for k,t in base.items()}
  d[i]=dict(two='D2' if z['D2']>=z['D1'] else 'D1',equality=z['D1']==z['D2'],expanded=min(z,key=lambda k:(-z[k],rank[k])) if i in opt else None,ref_chars=len(a),overlap={k:str(s) for k,s in z.items()},A=h(a),question=h(q),exact=any(t.strip()==a.strip() for t in base.values()))
 save(R/'choices.json',d);print('sealed',len(d),len(opt),h((R/'choices.json').read_bytes()))
