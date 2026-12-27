from pathlib import Path
import json,sys,hashlib
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R.parent/'judge-self-loop-20261214/run/bin'))
from lex import lexical
frame=json.loads((R/'inputs/frame.json').read_bytes())
flags={};selected={}
for kind,qs in frame['intake'].items():
 s=[]
 for j,row in enumerate(qs):
  o=lexical(row['q']);flags[row['id']]=o
  if any(o.values()):continue
  s.append({**row,'rank':j})
 selected[kind]=s
print({k:len(v) for k,v in selected.items()})
file=R/'inputs/screened.json'
a=dict(screen=flags,eligible=selected)
if file.exists():assert json.loads(file.read_bytes())==a
else:file.write_text(json.dumps(a,sort_keys=True,ensure_ascii=False))

