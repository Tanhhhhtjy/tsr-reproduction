"""Link fitted DPO checkpoints to actual fit-file digests. Output counts only."""
import itertools,hashlib,json,collections
from pathlib import Path
R=Path(__file__).resolve().parents[1];B=R.parent/'judge-stage1-20261119/rebuild';D=B/'run'
def sha(x):return hashlib.sha256(x).hexdigest()
def sig(*values):return sha(json.dumps(values,ensure_ascii=False).encode())
man=json.loads((B/'run-files-sha256.json').read_bytes())
files={};data={}
for label,m,r,k,parent in [('F0','Mf0',0,1,'M0'),('H','M1',0,2,'M0'),('F1','Mf1',1,1,'M1')]:
 path=D/f'data/iter{r}/D{k}/train.json';body=path.read_bytes()
 cfg=(D/'configs'/(m+'.yaml')).read_text()
 assert sha(body)==man[str(path.relative_to(D))]
 assert 'model_name_or_path: '+str(D/'models'/parent)+'\n' in cfg
 assert str(path.parent)+': 1.0' in cfg and all(x in cfg for x in ['num_train_epochs: 1\n','learning_rate: 5.0e-07\n','beta: 0.1\n','seed: 42\n'])
 rows=[]
 for ln in body.splitlines():
  a=json.loads(ln)
  q=a['prompt'];c=a['chosen'][-1]['content'];d=a['rejected'][-1]['content']
  assert a['chosen'][-2]['content']==a['rejected'][-2]['content']==q
  rows.append((sig(q),sig(q,c),sig(q,d),sig(q,c,d),sig(' '.join(q.casefold().split()))))
 data[label]=rows
 files[label]=dict(model=m,parent=parent,fitfile=str(path.relative_to(D)),sha256=sha(body),n=len(rows),unique_q=len({r[0] for r in rows}))
overlap={}
for a,b in itertools.combinations(data,2):
 counts={}
 for idx,name in enumerate(['prompt','prompt_chosen','prompt_rejected','prompt_chosen_rejected','prompt_case_whitespace']):
  x,y=[collections.Counter(r[idx] for r in data[t]) for t in [a,b]]
  counts[name]=dict(unique=len(x&y),rows=sum((x&y).values()))
 overlap[a+'_'+b]=counts
res=dict(inputs=files,intersections=overlap,unit='Exact digest intersections; rows count multiset overlap, unique counts the keys once. Full fit files before optimizer drop_last or truncation. Fuzzy duplicates not measured.')
p=R/'checks/lineage.json'
if p.exists():assert json.loads(p.read_bytes())==res
else:p.write_text(json.dumps(res,indent=1,sort_keys=True)+'\n')
print(res)

