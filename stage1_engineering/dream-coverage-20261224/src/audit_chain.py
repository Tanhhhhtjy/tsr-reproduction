"""Reconstruct corrected cases from deck order over slots and a second spine of original trace codes."""
import pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from audit import R,h,hh,cor,Counter,walk,votes,scores,full,tr,c2,mi,hb,tb,judge,search,lose_table,emit
import json
chain=json.loads((R/"checks/chain.json").read_bytes())
for name,signature in chain['input'].items():assert h(R.parent.parent/name)==signature
assert set(chain['queue'])=={hh(k)for k in cor}
rawseq={}
for item in cor:
 order=walk[item]['h'];stop=order[-1];assert votes[stop]==['Y','Y']and scores[stop]==5
 relevant=[d for d in order[1:]if scores[d]==5]
 tags={s['key']:c2[s['seq']]for s in tr if s['root']==item and s['top']}
 value=''.join(tags.get(a,'U')for a in relevant)
 assert value==chain['queue'][hh(item)] and len(value)==full[item]['depth']
 assert all( (s=='U') == (votes[k] not in (['N','N'],['Y','Y'])) for s,k in zip(value,relevant))
 rawseq[item]=value
early=Counter(''.join(s[:-1]for s in rawseq.values()))
assert chain['earlier']==early
cells=0
for name,block in [('once','RTXUC'),('R','TXUC'),('R+U','TXC'),('R+T','XUC'),('R+T+U','XC'),('until_C','C')]:
 out=chain['by_rule'][name];ok=set();stops=Counter()
 assert set(chain['types'][name])==set('RTXUC')-set(block)
 for n,q in rawseq.items():
  pos=min(q.index(s) for s in block if s in q)
  if pos==len(q)-1:ok.add(n)
  stops[q[pos]]+=1
 assert len(ok)==out['n']and out['first_stop']==stops
 for mode,added in [('alone',set()),('MI_once',{u for u in mi if full[u]['depth']==1}),('MI_all',mi)]:
  scenario=out['scenarios'][mode];record=scenario['result']
  add=ok|added;final=hb|add
  assert record['both']==judge(final)and record['n_total']==len(final)and record['n']==len(add)
  assert (record['t_success'],record['t_failure'])==(len(add&tb),len(add-tb))
  assert record['skip_total']==sum(full[u]['depth']for u in add)
  x,y,cost,n=search(add)
  assert (x,y,cost)==(record['need_favorable'],record['need_any'],record['skip_min'])
  if record['both']['clear']:
   i,jj,q=lose_table(len(add&tb),len(add-tb));assert (i,jj)==(record['lose_at_most_best'],record['lose_at_most_worst'])
  else:assert record['lose_at_most_best']==record['lose_at_most_worst']==None
  x,y,_,_=search(cor-ok,add)
  assert scenario['need_from_stopped']==dict(min_add=x,min_regardless=y,already=len(add),remaining=len(cor-ok))
  cells+=1
assert cells==18
obj=dict(ok=True,original=h(R/'checks/independent.json'),secondary=h(R/'checks/chain.json'),panels=cells,earlier=early,audit=h(pathlib.Path(__file__)))
print(emit(R/'checks/chain-audit.json',obj),obj)
