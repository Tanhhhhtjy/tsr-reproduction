"""Post hoc intersection of existing gestures: independent Y and initial direct preference, never vote by proxy."""
import sys,collections
from pathlib import Path
S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S.parent/'src'))
from select_pool import R,get,pin,store,sha,archive
cod=get(S/'rows.json');ind=get(S/'checks/secondary.json')['detail'];scores=get(R/'checks/labels.json')['by_id']
pools={side:get(archive/'ours/x/pipeline_data/iter1'/('1_'+side+'_judgement.json')) for side in ('chosen','future')}
pairs=get(R/'census/rows.json')
outputs={}
for i,s in ind.items():
 b=cod[i];assert not b['risk']
 opts={};labels=collections.defaultdict(set)
 orig=scores[i]['positive_score']
 for side in pools:
  r=pools[side][int(i)]
  if len(r['responses'])!=len(r['scores']):continue
  for t,z in zip(r['responses'],r['scores']):
   labels[sha(i+'::'+t.strip())].add(z)
 for c,marks in b['marks'].items():
  if c=='g':continue
  comp=pairs[i]['items'].get(c,{})
  rev=comp.get('label','').startswith('other')
  if rev:assert comp['left']<0 and comp['right']<0
  tie=orig==5 and labels[c]=={5.}
  opts[c]=[marks=='YY',rev,tie]
 assert sum(x[0] and x[1] for x in opts.values())==sum(n for v,n in s['archived_comparison'].items() if v.startswith('other'))
 assert sum(x[0] and x[2] for x in opts.values())==s['self_score'].get('equal',0)
 outputs[i]=dict(repeated_no=s['orig']=='NN',original_score=orig,n_yy=s['yy'],direct_and_yy=sum(a and b for a,b,c in opts.values()),tie_and_yy=sum(a and c for a,b,c in opts.values()),same_answer_all=sum(a and b and c for a,b,c in opts.values()),alternatives_at_five=sum(c for a,b,c in opts.values()))
def summarize(t):
 return dict(n=len(t),unbound=sum(v['original_score']==None for v in t),five=sum(v['original_score']==5 for v in t),questions={k:sum(v[k]>0 for v in t) for k in ['n_yy','direct_and_yy','tie_and_yy','same_answer_all']},responses={k:sum(v[k] for v in t) for k in ['n_yy','direct_and_yy','tie_and_yy','same_answer_all','alternatives_at_five']})
out={'scope':'exploratory intersection, not a selection algorithm or an independent replication','by_id':outputs,'all':summarize(list(outputs.values())),'repeated_no':summarize([v for v in outputs.values() if v['repeated_no']]),'script':pin(Path(__file__))}
store(S/'checks/overlap.json',out)
print(out['all'],out['repeated_no'])
