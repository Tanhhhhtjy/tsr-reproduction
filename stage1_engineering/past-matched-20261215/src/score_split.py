"""Descriptive only. Historical tie/strict counts only for the preselected nearest pair."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from select_pool import archive,R,get,pin,store,sha
fd=archive/'ours/x/pipeline_data/iter1'
srcs={k:fd/('1_'+s+'_judgement.json') for k,s in [('a','rejected'),('b','chosen'),('f','future')]}
def valid(t):return type(t) in (float,int) and 0<=t<=5
def prep():
 pools={k:get(f) for k,f in srcs.items()}
 rows={}
 for i,txt in get(R/'private/texts.json').items():
  m=get_meta[i];k=m['nearest'];j=m[k]['slot'];q=txt['q'];w=txt['g'].strip()
  items={s:pools[s][int(i)] for s in pools}
  assert all(r['prompt']==q for r in items.values())
  vals=[(s,h) for s in ['b','f'] for h,t in enumerate(items[s]['responses']) if w==t.strip()]
  assert items[k]['responses'][j]==txt[k]
  good=all(len(items[s]['scores'])==len(items[s]['responses'])==7 for s in ['a','b','f'])
  p={items[s]['scores'][h] for s,h in vals} if good else set()
  a=next(iter(p)) if len(p)==1 else None;b=items[k]['scores'][j] if good else None
  cat='unbound' if not (valid(a) and valid(b)) else ('tied' if a==b else 'positive' if a>b else 'negative')
  rows[i]=dict(source=k,positive_score=a,other_score=b,distinct_hits=len(vals),status=cat)
 spec=dict(code=pin(Path(__file__)),archive={s:pin(f) for s,f in srcs.items()},scope=pin(R/'checks/before-join.md'),by_id=rows)
 store(R/'checks/labels.json',spec)
 print(collections.Counter(v['status'] for v in rows.values()))
def summarize():
 r=get(R/'checks/labels.json');a=get(R/'rows.json')
 table={}
 for t in a:
  if not t['pairs'] or t['risk']:continue
  z=r['by_id'][str(t['i'])];assert t['fixed']==z['source']
  cat=z['status'];lab=t['pairs'][t['fixed']]['label']
  table.setdefault(cat,collections.Counter())[lab]+=1
 assert sum(sum(q.values()) for q in table.values())==get(R/'results.json')['all']['nearest']['n']
 store(R/'checks/self-score.json',table);print(table)
if __name__=='__main__':
 get_meta=get(R/'checks/ours.json')
 if sys.argv[1]=='prepare':prep()
 elif sys.argv[1]=='join':summarize()
 else:raise RuntimeError

