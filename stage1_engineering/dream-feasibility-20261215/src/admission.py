"""Reapply the pinned admissibility logic to a previously released index list only."""
from pathlib import Path
from collections import Counter
import sys,hashlib,json
R=Path(__file__).resolve().parents[1]
B=R.parent/'judge-stage1-20261119/rebuild'
D=B/'run'
S=B/'src/frozen/src'
def load(p):return json.loads(p.read_bytes())
def hash_bytes(b):return hashlib.sha256(b).hexdigest()
files={}
manifest=load(B/'run-files-sha256.json')
def checked(name):
 b=(D/name).read_bytes();h=hash_bytes(b)
 assert h==manifest[name]
 files[name]=h
 return b
sys.path.insert(0,str(S))
from score_validation import remove_invalid_candidates
from length_pairing import select_first_distinct_pair as select
rows=load(R/'replay.json')['rows'];ix=[r['idx'] for r in rows];assert len(ix)==len(set(ix))==100
def candidates(label):
 d=json.loads(checked('data/iter1/1_'+label+'_judgement.json'))
 assert len(d)==5000
 return [remove_invalid_candidates(d[i]) for i in ix]
c,r,f=map(candidates,('chosen','rejected','future'))
def key(q,x,y):return hash_bytes(json.dumps([q,x,y],ensure_ascii=False).encode())
def index(name):
 result=Counter()
 for line in checked(name+'/train.json').splitlines():
  x=json.loads(line)
  result[key(x['prompt'],x['chosen'][-1]['content'],x['rejected'][-1]['content'])]+=1
 return result
d1=index('data/iter1/D1'); d2=index('data/iter1_future_tie_charcap_distinct/D2')
counts=Counter(); reasons=Counter();rows=[]
for i,a,b,z in zip(ix,c,r,f):
 q=a['prompt'];assert b['prompt']==q==z['prompt']
 p1=select(a,b,max_chosen_characters=2500)
 p2=select(a,b,z,max_chosen_characters=2500)
 for pool,label,h in [(p1,'D1',d1),(p2,'D2',d2)]:
  counts[label+'_kept']+=pool['valid']
  if pool['valid']:
   po=key(q,pool['chosen']['text'],pool['rejected']['text'])
   assert h[po]>0,(i,label)
   h[po]-=1
  else:reasons[label+'_'+pool['reason']]+=1
 hi=lambda d:max(d['scores'],default=-1)
 both=p1['valid'] and p2['valid']
 route='dropped'
 if p2['valid']:
  route='Mi' if p2['chosen']['source']=='Mi' else ('Mf_tie' if hi(a)==hi(z) else 'Mf_strict')
  counts[route]+=1
  counts['Mf_tie_5']+=int(route=='Mf_tie' and hi(z)==5)
  counts['expect_Mf_without_tie_priority']+=int(hi(z)>hi(a))
  counts['three_or_more_future_at_max_with_cap_distinct']+=sum(s==p2['chosen_score'] and len(x)<=2500 and x.strip()!=p2['rejected']['text'].strip() for x,s in zip(z['responses'],z['scores']))>=3
 counts['joint']+=int(both)
 counts['only_D2']+=p2['valid'] and not p1['valid']
 counts['only_D1']+=p1['valid'] and not p2['valid']
 counts['both_dropped']+=not p1['valid'] and not p2['valid']
 diff=both and p1['chosen']['text']!=p2['chosen']['text']
 counts['actual_changed_on_joint']+=int(diff)
 counts['changed_tied']+=int(diff and route=='Mf_tie')
 counts['same_rejected_on_joint']+=int(both and p1['rejected']['text']==p2['rejected']['text'])
 rows.append(dict(idx=i,D1=p1['valid'],D2=p2['valid'],Mi_max=hi(a),Mf_max=hi(z),route=route,changed_if_joint=diff))
assert sum(counts[k] for k in ('joint','only_D1','only_D2','both_dropped'))==len(ix)
output=dict(source={s:hash_bytes((S/s).read_bytes()) for s in ['score_validation.py','length_pairing.py','build_pairs.py']},index=hash_bytes((R/'replay.json').read_bytes()),inputs=files,n=len(ix),counts=counts,reasons=reasons,rows=rows)
print(dict(counts),dict(reasons))
p=R/'admission.json'
if p.exists():assert load(p)==output
else:p.write_text(json.dumps(output,indent=1,sort_keys=True)+'\n')

