from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from archives import *
files={}
for k in ('graphs','independent','normalized','no-role','alignment','audit-extra','contrast','contrast-verified'):
 files[k]=sumfile(R/'checks'/(k+'.json'))
t=data('checks/graphs.json')
numbers=data('checks/no-role.json')['groups']
z=data('checks/alignment.json')
c=data('checks/contrast.json')['statistics']
for p in ['REPORT.md','REPLAY.md',*(A/f for f in ('DECISION.md','OUTCOME.md','ALIGNMENT.md','TRANSFER.md'))]:
 p=R/p
 for a in re.findall(r'\]\(([^)]+)\)',p.read_text()):assert (p.parent/a).is_file(),a
assert all(data('checks/'+x+'.json')['verified']for x in ('independent','audit-extra','contrast-verified'))
assert t['groups']['all']['combined']['arcs_on_cycles']==0 and t['groups']['active']['combined']['edge_gaps']=={'1':12736}
assert [numbers[x]['improved']for x in ('all','M0','M1')]==[121,92,29]
assert z['all']['counts']['-1']['positive']==29 and z['all']['counts']['1']['positive']==71
assert round(c['S']['extra']['mean'],3)==.305 and round(c['Q']['extra']['mean'],3)==.496
print(put('summary.json',dict(evidence=files,full=t['groups']['all']['combined'],reconstructed=t['groups']['active']['combined'],no_label=numbers,source_and_quality=c,after_audit={'all':z['all'],'clean':z['complete']},physical_generation_changed=False,neural_training_performed=False,scope='analytic counterexample and archived numbers',new_reviews=0,external=0,gpu_seconds=0)))
