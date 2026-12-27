import sys,pathlib,ast,re
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from analysis import *
from tree import *
plan();assert not list((R/'raw').iterdir())and not(R/'protocol.json').is_file()
for p,h in read('checks/preflight.json')['origins'].items():bind(P/p,h)
for p in (R/'src').glob('*.py'):ast.parse(p.read_text())
codes=read('inputs/definition.json')['codes']
weight,groups=reference();assert codes==groups
src0=old(S,'src/analysis.py',False).read_text()
assert src0[src0.index('def vector'):src0.index('def aggregate')] in (R/'src/analysis.py').read_text()
g=read('inputs/groups.json');f=read('inputs/F.json')
sent=read('private/controls.json')
allids=[];sh=[];physical=set()
for u in batches(g,f,8):
 allids.extend(u)
 rr=[f[i]for i in u]
 t=split(rr);sh.append(list(steps(t)))
 for j in range(0,len(u),4):
  expected=[sorted([k for t0 in FORMS for k in p['ids'][t0][z]])for p in sent.values()for z in range(2)]
  assert sorted(u[j:j+4])in expected
 for i in range(len(u)*2):
  ids=sum([t[0][0],t[1][i//8],t[2][i//2],t[3][i]],[])
  assert digest(canon(ids))==f[u[i//2]]['physical'][i%2]
  physical.add(digest(canon(ids)))
assert len(physical)==1024 and sorted(allids)==sorted(f) and len(sh)==16
tests=guards()+gatetests()
def toy():
 def fake(n=64):
  return {k:{'native':dict(both=22,valid=n),'similarity':dict(both=22,valid=n),'vs_native':dict(sources=dict(p=.05))}for k in FORMS}
 g={'all':fake(122),'math':fake(61),'rule':fake(61)}
 dec=lambda:judge(g)['decision']
 assert dec()=='REVIEW_ONLY'
 g['all']['prose']['vs_native']['sources']['p']=.050001
 assert dec()=='STOP_PROSE'
 g['all']['prose']['vs_native']['sources']['p']=.05
 g['math']['prose']['similarity']['both']=21
 assert dec()=='STOP_PROSE'
 g['math']['prose']['similarity']['both']=22;g['rule']['prose']['native']['both']=23
 assert dec()=='STOP_PROSE'
 g['rule']['prose']['native']['both']=22;g['math']['short']['native']['valid']=60
 assert dec()=='STOP_INSTRUMENT'
 g['math']['short']['native']['valid']=61;g['all']['prose']['native']['valid']=121
 assert dec()=='STOP_INSTRUMENT'
 return 6
tests+=toy()
save('checks/static.json',dict(tests=tests,physical=len(physical),subtrees_checked=True,score_reference_identical=True,raw_empty=True,reuse_of_model_manifest=orig[S],preference_positions=0))
d=old(S,'protocol.json')
out={k:d[k]for k in ['max_cores','precision','deterministic','device','no_protected','training','draft_generation','no_external','witness_max_logit_diff','witness_max_L_diff','definition']}
items=[str(p.relative_to(R))for prefix in ['inputs','private','src','checks']for p in (R/prefix).iterdir()if p.is_file()]+['../../analysis/'+R.name+'/DECISION.md']
out.update(status='LOCKED_NEW_PROSE_TRANSFER_ONLY',seed=2026122702,bindings={k:sha(R/k)for k in items},inherited=orig[S],d=256488,reference_hash=digest(weight.tobytes()),reference_positions=512,new_positions=1024,technical_slots=16,
           questions_per_batch=8,batch_shapes=sh,raw_positions_tokens=sum(2*len(r['pre'])+sum(map(len,r['tail']))for r in f.values()),primary='similarity on prose',formula='same immutable signed first-logit reference as S; 12 yes/no ids excluded; per-readout centering; never subtract masked controls; native L pass less fail divided by 2',
           arms=['native','similarity'],domains=['math','rule'],witness=read('checks/F-binding.json')['witness'],guards=tests,rank=dict(valid_forms=['prose','short'],valid=122,per_domain=61,primary_form='prose',both_per_domain=22,p_one_sided=.05,no_decline_either=True))
pk=save('protocol.json',out)
save('freeze.json',dict(sha256=pk,utc=now(),raw_empty=True))
assert protocol()==out;print(pk,tests,sh[0],sum(j for i,j in sh),out['raw_positions_tokens'])
