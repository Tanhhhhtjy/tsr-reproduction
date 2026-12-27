"""Audit all local artifacts, cross-study input hashes and aggregate results without creating anything."""
from pathlib import Path
from html.parser import HTMLParser
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
seen={}
def test(p,h):
 p=p.resolve()
 assert p.is_relative_to(P)and p.is_file(),p
 if p not in seen:seen[p]=sha(p)
 assert seen[p]==h,p
def doc(k):return get('checks/'+k+'.json')
local=R/'SHA256SUMS'
if local.exists():
 files=set()
 for line in local.read_text().splitlines():
  p=R/line[66:];assert p.resolve() not in files
  test(p,line[:64]);files.add(p.resolve())
 assert files=={p.resolve()for d in (A,R)for p in d.rglob('*')if p.is_file()and p!=local}
else:assert sys.argv[1:]==['package-preview']
for f in (R/'checks').glob('*.json'):
 j=load(f)
 if isinstance(j,dict):
  for key in ('pins','inputs','input_pins'):
   if key in j:
    for p,h in j[key].items():test(P/p,h)
for nm in ['vote-audit','independent','budget-audit','choice-audit','choice-sensitivity','sensitivity-audit','effort-audit']:
 assert doc(nm)['verified']
for a,b,d in [('binding','joined_sha','linked'),('vote-audit','derived_hash','recovered'),('budget-audit','sha','budget'),('budget','rows_sha','budget-rows'),('effort-audit','summary_hash','optimistic-effort'),('selection','rows_sha','selection-rows'),('choice-audit','binding_sha','selection'),('choice-sensitivity','selection_sha','selection-rows'),('sensitivity','rows_sha','sensitivity-rows')]:
 test(R/'checks'/(d+'.json'),doc(a)[b])
test(R/'summary.json',doc('independent')['summary_sha'])
keys=set(doc('linked'))
assert len(keys)==139 and all(set(doc(n))==keys for n in ('recovered','budget-rows','selection-rows','sensitivity-rows')) and {z['i'] for z in doc('roles')}==keys
v=doc('vote-audit');assert v['vote_entries']==2*(v['individual_texts']+v['unique_pairs'])==4710
trial=get('summary.json')['all'];a=trial['policies']
assert [(a[k]['confirmed'],a[k]['upper'])for k in choices()]==[(21,21),(30,30),(50,51),(50,53),(62,75),(68,82)]
assert [a[k]['confirmed']for k in ('H_R','HB_peer','R_HB','trio_keep','trio')]==[24,15,15,36,46]
assert trial['full_diagnosis']==dict(certified=68,no_approved=50,no_rejected=7,missing_edge=14)
assert doc('sensitivity-audit')['reverse_bounds']['wrong_both_R_strict_only']==5
assert doc('sensitivity-audit')['reverse_bounds']['replace_R']==1
assert doc('sensitivity')['program_by_origin']['all']['D1_used']==139
assert sum(trial['strict_three'].values())==139
for k,eff,h,r,m,t in [('fixed',[42,10],[11.5833,20.7245],[5.5082,11.4469],[-14.0122,8.9057],[-17.378,3.2478]),('paid',[65,5],[10.4098,18.3269],[4.4837,9.1061],[-17.4,4.3527],[-18.8269,.4229])]:
 z=doc('selection')['results']['all'][k];f=doc('optimistic-effort')[k]
 assert [f[g]['min_missing_edges']for g in ('favour_mix','favour_current')]==eff
 eq=lambda x:[round(y,4)for y in x]
 assert eq(z['support mix_first'])==h and eq(z['reverse mix_first'])==r
 assert eq(doc('budget')['all'][k]['minmax']['mix_h'])==m
 assert eq(doc('choice-sensitivity')['cases']['all'][k]['support mix_first minus H_first'])==t
assert doc('effort-audit')['known_row_costs']==820 and doc('choice-audit')['slot_marginals']==26224
assert not any(get('progress.json')[k]for k in ('gpu_seconds','models','training','new_votes','api','model_running','generated'))
links=[]
class Scan(HTMLParser):
 def __init__(self):super().__init__();self.bars=0;self.ids=set()
 def handle_starttag(self,tag,attrs):
  z=dict(attrs)
  assert tag not in ('iframe','script','object','form','img','video')
  if 'href'in z:links.append(R/z['href'])
  if 'id'in z:self.ids.add(z['id'])
  if 'bar'in z.get('class','').split():self.bars+=1
q=Scan();q.feed((R/'index.html').read_text());q.close()
assert q.bars==18 and q.ids=={'fix','pay'}
for d in (A,R):
 for m in d.glob('*.md'):
  for v in re.findall(r'\]\(([^)]+)\)',m.read_text()):links.append(m.parent/v.split('#')[0])
for p in links:
 if p==local and not local.exists():continue
 assert p.resolve().is_relative_to(P) and p.exists(),p
print(dict(verified=True,artifact_hashes=len(seen),links=len(links),offline_bars=q.bars,files_in_manifest=len(files) if local.exists()else 0,source_votes=4710,choice_checks=26224,gpu_seconds=0))

