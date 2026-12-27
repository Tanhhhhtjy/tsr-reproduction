"""Read the old labels only after the ballot-independent decisions are sealed."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from stats import panel
def main():
 lock=read(R/'checks/predictions.json');assert lock['choices']==hfile(R/'decisions.json') and lock['raw']==hfile(receipt('M1'))
 m=read(R/'inputs/mapping.json');d=read(R/'decisions.json')
 j=read(J/'rows.json');pub=read(U/'run/ratings.json')
 for i,z in d.items():
  for key,group in z.items():
   for r in group['slots']:
    k=r['name']
    if m[i]['panel']=='public':v=pub[k]['a']+pub[k]['b']
    else:
     assert j[i]['panel']=='old' and j[i]['q']==m[i]['question']
     v=j[i]['votes'][k]
    assert len(v)==2 and not set(v)-set('YNU')
    r['y']=v
 write(R/'rows.json',d)
 k1={i:x for i,x in d.items() if 'archive' in x}
 k2={i:x for i,x in d.items() if 'base' in x}
 assert len(k1)+len(k2)==len(d)
 a=['base','forward','reverse']
 p=dict(archive=panel(k1,['archive']),public=panel(k2,a))
 other={'two':panel(k1,['pair']),**{g:panel(k2,[g])for g in a}}
 for name,t,design in [('old',k1,['archive']),('public',k2,a)]:
  r={i:z for i,z in t.items() if not m[i]['trim'] and not m[i]['early']}
  if r:other[name+'_clean']=panel(r,design)
 full=len(k1)>=52 and len(k2)>=29
 ok=all(r['passes']for t in p.values()for r in t['contrast'].values())
 route='SUPPORT_UNDERPOWERED' if not full else ('CONSISTENT_DEVELOPMENT_SIGNAL' if ok else 'TRANSFER_NOT_ESTABLISHED')
 out=dict(protocol=hfile(R/'protocol.json'),route=route,summary=p,secondary=other,decisions=lock['choices'],rows=hfile(R/'rows.json'),api=0,training=0,new_text=0,gpu_seconds=read(R/'resource-ledger.json')['seconds'])
 write(R/'summary.json',out)
 print(route,{k:[q['yes']for q in z['selection'].values()]for k,z in p.items()})
if __name__=='__main__':main()
