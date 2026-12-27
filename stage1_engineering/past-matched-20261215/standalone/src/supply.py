"""Size a possible later audit, no text release or outcome inference."""
import sys,collections,statistics
from pathlib import Path
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S.parent/'src'))
from select_pool import R,get,pin,store,sha,archive
fd=archive/'ours/x/pipeline_data/iter1'
cases=[v['idx'] for v in get(S/'rows.json') if v['arm']=='g' and v['group']=='fixed' and v['verdict']=='no' and not v['risk']]
assert len(cases)==18
src={n:fd/('1_'+n+'_judgement.json') for n in ['chosen','future']}
qs=get(R/'private/texts.json')
res={}
for name,path in src.items():
 data=get(path)
 for i in cases:
  g=qs[i]['g'].strip()
  assert data[int(i)]['prompt']==qs[i]['q']
  res.setdefault(i,{})[name]={sha(t.strip()) for t in data[int(i)]['responses'] if 0<len(t)<=2500 and t.strip() and g!=t.strip()}
def counts(s):
 if s=='all':return [len(v['chosen']|v['future']) for v in res.values()]
 return [len(v[s]) for v in res.values()]
out={k:dict(questions_supported=sum(n>0 for n in counts(k)),unique=sum(counts(k)),min=min(counts(k)),max=max(counts(k)),median=statistics.median(counts(k))) for k in ['chosen','future','all']}
store(S/'checks/next-supply.json',dict(questions=len(cases),raw_layout_only=out,scope='Feasibility counts only. Nonempty distinct stripped texts <=2500 other than original. Prior to safety screening. Not graded or displayed.',inputs={k:pin(v) for k,v in src.items()},script=pin(Path(__file__))))
print(out)

