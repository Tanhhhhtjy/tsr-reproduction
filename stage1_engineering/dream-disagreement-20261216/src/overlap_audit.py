"""Check earlier blind packet plus any response from old chain. Descriptive sensitivity, no replacement of primary data."""
import sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import *
def main():
 prev=read(R/'checks/full-legacy.json')
 d={i:r for i,r in read(R/'rows.json').items() if r['panel']=='extension'}
 x={}
 for i in d:
  record=prev['items'][i]
  x[i]=set(record['previous_near']+record['previous_exact'])
 results={}
 for label,keep in [('no_prior_review_answer',lambda i:not x[i]),('no_main_overlap',lambda i:not set('BH')&x[i]),('no_prior_response',lambda i:not x[i] and not prev['items'][i]['previous_pool_intersection']),('same_question_previous_packet',lambda i:prev['items'][i]['previous_review']),('other_question',lambda i:not prev['items'][i]['previous_review'])]:
  sub=[r for i,r in d.items() if keep(i)]
  results[label]=dict(n=len(sub),outcomes={k:sum(r['outcomes'][k] for r in sub) for k in ['P','D','F','alwaysH']},compares={k:compare(sub,'P',k)['main'] for k in ['D','F','alwaysH','SP'] if any(k in r['choice'] for r in sub)})
 write(R/'checks/overlap-robustness.json',dict(code=hfile(Path(__file__)),prior=hfile(R/'checks/full-legacy.json'),rows=hfile(R/'rows.json'),measures=results))
 print({k:r['n'] for k,r in results.items()})
if __name__=='__main__':main()

