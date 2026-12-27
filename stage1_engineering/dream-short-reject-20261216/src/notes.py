"""Extract anonymous IDs for already-decided cases. Read only existing note fields, never the answers.
Run with 'view START STOP' for scoped internal coding. Exports hashes and analyst tags only.
"""
from pathlib import Path
import json,sys,hashlib,collections
R=Path(__file__).resolve().parents[1]; J=R.parent/'dream-disagreement-20261216'
def read(p):return json.loads(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def selected():
 data=read(R/'checks/used.json')
 targets={}
 for panel,rows in data.items():
  for x in rows:
   if x['stratum']!='R_short':continue
   if x['rv']=='NN':targets[x['id'],'R']=(panel,x['j'],'short_rejected')
   if x['rv']=='YY'and x['hv']=='NN'and panel=='primary'and x['pair']=='R':targets[x['id'],'H']=(panel,x['j'],'long_selected_in_conflict')
 return targets
def notes():
 tg=selected()
 m=read(J/'private/candidate-map.json')
 pk=read(J/'checks/candidate-pack.json')
 result={}
 for team,ss in enumerate(pk['teams']):
  for s in ss:
   pairs=[(bid,tuple(pair)) for bid,pair in m[s].items() if tuple(pair) in tg]
   if not pairs:continue
   votes=read(J/'review'/s/'votes.json')
   for bid,pair in pairs:
    mark,note=votes[bid]
    assert mark=='N' and isinstance(note,str)
    a=sha(('diagnostic-20261216:'+bid).encode())
    assert a not in result
    result[a]=[pair,team,note]
 assert len(result)==2*len(tg)
 return [(q,*result[q])for q in sorted(result)]
if __name__=='__main__':
 if sys.argv[1]=='view':
  lo,hi=map(int,sys.argv[2:4])
  for i,(_,_,_,y)in enumerate(notes()[lo:hi],lo):print(i,y)
 else:
  print(len(notes()))

