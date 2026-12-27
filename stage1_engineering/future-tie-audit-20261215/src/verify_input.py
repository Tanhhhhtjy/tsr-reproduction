"""Recover D1/D2 by a separate parser / source-priority search. No private mapping."""
import json,hashlib,collections,re,os
from pathlib import Path
R=Path(__file__).resolve().parents[1]; E=R.parent;P=E.parent
os.umask(0o077)
def h(b):return hashlib.sha256(b.encode() if type(b)==str else b).hexdigest()
def read(f):return json.loads(f.read_bytes())
def put(p,z):
 if p.exists():assert read(p)==z
 else:p.write_text(json.dumps(z,indent=1,sort_keys=True,ensure_ascii=False)+'\n')
def bind():
 a=read(R/'protocol.json');assert read(R/'freeze.json')['sha256']==h((R/'protocol.json').read_bytes())
 old=read(E/'dream-feasibility-20261215/admission.json')
 d=E/'judge-stage1-20261119/rebuild/run'
 sam=read(P/'tsr-diag-20261109/out/ours_sample.json')
 assert set(x['idx'] for x in old['rows'])==set(sam['S100'])
 valid={};inputs={}
 for side in ['chosen','future','rejected']:
  p=f'data/iter1/1_{side}_judgement.json';buf=(d/p).read_bytes()
  assert h(buf)==old['inputs'][p]
  data=json.loads(buf); inputs[side]={};valid[side]={}
  for i in sam['S100']:
   z=data[i];assert len(z['judgments'])==len(z['responses'])==7
   valid[side][i]=[];inputs[side][i]=h(z['prompt'])
   for j,task in enumerate(z['judgments']):
    if len(task)!=1:continue
    tags=re.findall(r'(?i)\bscore:\s*(\S+)',task[0])
    if len(tags)!=1:continue
    s=tags[0].strip('*'+'`').rstrip('.,;')
    if re.fullmatch(r'[+-]?(?:[0-9]+[.]?[0-9]*|[.][0-9]+)',s) and 0<=float(s)<=5:
     valid[side][i].append((float(s),z['responses'][j],j))
 assert inputs['chosen']==inputs['future']==inputs['rejected']
 sets=[]
 for file in ('data/iter1/D1/train.json','data/iter1_future_tie_charcap_distinct/D2/train.json'):
  body=(d/file).read_bytes();assert h(body)==old['inputs'][file]
  sets.append({(h(v['prompt']),h(v['chosen'][-1]['content']),h(v['rejected'][-1]['content'])) for v in map(json.loads,body.splitlines())})
 selected={}; raw=read(R/'checks/rows.json')
 for i in sam['S100']:
  q=inputs['chosen'][i];m=valid['chosen'][i];w=valid['future'][i];p=valid['rejected'][i]
  if not all(any(s==5 for s,t,j in ls) for ls in (m,w)):continue
  low=min(s for s,t,j in m+p)
  if low>=5:continue
  negs=[t for s,t,j in m if s==low] or [t for s,t,j in p if s==low]
  picks=[next(((t,n) for s,t,j in ls for n in negs if s==5 and len(t)<=2500 and t.strip()!=n.strip()),None) for ls in (m,w)]
  if not all(picks) or picks[0][0]==picks[1][0]:continue
  (old_t,foe),(new_t,other)=picks
  assert foe==other and (q,h(old_t),h(foe)) in sets[0] and (q,h(new_t),h(foe)) in sets[1]
  selected[str(i)]=dict(q=q,D1=h(old_t),D2=h(new_t),L1=len(old_t),L2=len(new_t),same_stripped=old_t.strip()==new_t.strip(),negative=h(foe),low=low)
 assert selected==raw and len(raw)==74
 deny={str(g['idx']) for g in read(E/'past-blind-20261215/rows.json') if g['risk']}
 assert set(a['precluded'])==set(raw)&deny
 lookup={(v['q'],v[s]):(k,s) for k,v in raw.items() if k not in deny for s in ('D1','D2')}
 assert len(lookup)==144
 for panel in a['panels']:
  group=set()
  for seat in panel:
   p=R/'review'/seat/'packet.json';assert h(p.read_bytes())==a['packets'][seat]['sha256']
   packet=read(p);assert len({v['prompt'] for v in packet})==len(packet)==48
   branch=collections.Counter()
   for v in packet:
    assert set(v)=={'id','prompt','answer'}
    k=(h(v['prompt']),h(v['answer']));assert k in lookup and k not in group
    group.add(k);branch[lookup[k][1]]+=1
   assert branch=={'D1':24,'D2':24}
  assert group==set(lookup)
 info=dict(rows=74,prior_removed=2,answers=144,blind_slots=288,unique_question_per_seat=True,actual_pair_membership=True,negative_identical=True,code=h(Path(__file__).read_bytes()),protocol=h((R/'protocol.json').read_bytes()))
 put(R/'checks/verified-input.json',info)
 return lookup
if __name__=='__main__':print(len(bind()),'blind answers verified')
