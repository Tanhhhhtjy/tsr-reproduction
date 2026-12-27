"""Count new specific error versus newly failing the WHOLE task, a distinct question."""
import sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src'))
from common_d import *
t=R/'trace'
assert read(t/'checks/verified.json')['verified']
r=read(t/'rows.json');main=read(R/'rows.json')
effects={}
for code in ['W01','W10','T10','T01']:
 labels={k:v for k,v in r.items() if v['matched'] and v['four_rater']==code}
 groups=collections.Counter()
 for k,v in labels.items():
  j=main[k[:-1]][k[-1]]
  before,after=[int(j[stage]['approved']) for stage in ['original','supplement']]
  groups[str(before)+str(after)]+=1
 effects[code]=dict(n=len(labels),questions=len({k[:-1] for k in labels}),arms=collections.Counter(v['arm'] for v in labels.values()),answer_qualified_before_after=groups)
 mapping=read(t/'summary.json')['tables'][code[0]+'both']['empty_control']
 assert mapping['sides'].get(code[1:],0)==len(labels)
write(t/'checks/whole_answer.json',dict(data=effects,source=hfile(t/'rows.json'),answers=hfile(R/'rows.json'),script=hfile(Path(__file__))))
print(effects)
