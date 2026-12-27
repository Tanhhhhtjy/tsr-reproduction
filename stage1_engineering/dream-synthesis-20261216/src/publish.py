"""Release compact offline tables. No raw text or credentials."""
from pathlib import Path
import io,csv,sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *
def table(file,records,fields):
 b=io.StringIO()
 w=csv.DictWriter(b,fieldnames=fields,lineterminator='\n')
 w.writeheader()
 w.writerows(records);p=R/'checks'/file;data=b.getvalue().encode('utf-8')
 if p.exists():assert p.read_bytes()==data
 else:p.write_bytes(data)
 return sha(p)
def main():
 data=read(R/'checks/aggregate.json');f=read(R/'checks/bridge.json');v=read(R/'checks/bridge-validation.json')
 ds=read(R/'checks/design.json');dz=read(R/'checks/design-validation.json')
 assert v['verified']and v['reference']==sha(R/'checks/bridge.json')and dz['verified']and dz['input_hash']==sha(R/'checks/design.json')
 assert f['from_prior']==sha(R/'checks/by-topic.json') and read(R/'checks/independent.json')['passed']
 paths={p.name:sha(p)for p in sorted((R/'checks').glob('*.json'))if p.name!='publication.json'}
 paths['finite.csv']=table('finite.csv',data['finite'],['k','any','five','first','uniform','present','ties'])
 q=read(R/'checks/by-topic.json');br=read(R/'checks/bridge-rows.json');vis=load('pair-shift','checks/visible-rows')
 group=read(R/'checks/finite.json')['buckets']
 case=[]
 for i in sorted(q,key=int):
  z=q[i];d=br.get(i,{})
  case.append(dict(development_row=int(i),inventory=z['group'],eligible=z['slots'],five=z['full'],good=z['yes'],good_at_five=z['yes5'],R_available=int(z['R_read']),
   R_origin=d.get('source'),pair_diagnosis=d.get('group'),delta_train=d.get('margin'),delta_through_stop=vis.get(i,{}).get('D'),
   M1_other_six=d.get('H6'),Mf1_other_six=d.get('B6')))
 assert len(case)==140 and len(br)==139 and sum(t['R_available']for t in case)==139
 assert sum(t['eligible'] for t in case)==1757 and sum(t['good_at_five']for t in case)==543
 paths['topics.csv']=table('topics.csv',case,list(case[0]))
 notes=[]
 for key,r in f['groups'].items():
  t=v['availability'][key];n=r['6']
  notes.append(dict(layer=key,topics=r['n'],opportunities_each=t['per_source'],M1_eligible=t['totals']['H_eligible'],Mf1_eligible=t['totals']['B_eligible'],M1_yes=n['H'],Mf1_yes=n['B'],change_pp=n['mean_delta_pp'],topics_better=n['win'],topics_worse=n['lose'],topics_same=n['tie'],rho=r['marginal_spearman']))
 paths['bridge.csv']=table('bridge.csv',notes,list(notes[0]))
 c=data['original_pairs']['all']['counts']
 cm=[[28,2,13],[41,28,17],[3,2,0]]
 raw=load('opportunity','rows');labels=[[0]*3 for i in range(3)]
 for i,d in br.items():
  if d['margin']<=0:continue
  m=raw[i];t=m['counts']['HR'];a={'YY':0,'NN':1}.get(m['votes']['H'],2)
  labels[a][0 if t['win']else 1 if t['loss']else 2]+=1
 assert labels==cm and sum(sum(t)for t in labels)==c['positive']==134
 data.update(scope='Retrospective on existing development materials only. Unchanged prior decisions. No additional testing, fitting, inference or external services in this synthesis.',
    status='DEVELOPMENT_SYNTHESIS_ONLY',cross_delta_positive=dict(rows=['H_accepted','H_rejected','H_unclear'],columns=['pair_H_wins','pair_R_wins','other'],cells=cm),
    posterior_groups=group,bridge=f,bridge_missing_bounds=v['arm_differences_bounds'],verified_checks=paths,
    proposed_only=dict(no_new_questions=True,case_n=480,alternative=.08,discordant_fraction=.3,directional_power_two_sided=ds['design']['480']['0.3']['0.08'],
      detecting_five_points=ds['design']['480']['0.3']['0.05'],resources=ds['projections']['480'],savings_in_legacy_frame=ds['costs']['saved_rate'],source_screening_required=True),
    brief='Keep the original outcome of each test. Separate reliable standalone positive, head-to-head direction, and negative difficulty. A prospective comparison would need unselected and unseen question groups.')
 emit('summary.json',data)
 print('topics',len(case),'delta table',cm,'validated',len(paths))
if __name__=='__main__':main()
