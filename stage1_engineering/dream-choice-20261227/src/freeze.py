import ast,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from readout import *
from tree import *
def review():
 plan();n=gatetests()
 for f in (R/'src').glob('*.py'):ast.parse(f.read_text())
 rec=read('checks/admission.json')
 for p,h in rec['bindings'].items(): bind(P/p,h)
 assert rec['layout']==sha(R/'inputs/F.json') and rec['definition']==sha(R/'inputs/definition.json')
 assert rec['n']==417 and rec['positions']==834 and rec['against']==2570 and rec['overlap']==0
 assert rec['admission']==sha(R/'checks/safety.json')and rec['script']==sha(R/'src/intake.py')
 assert read('checks/safety.json')['per_item_old_allowances']==2
 a=(R/'src/layout.py').read_text()
 assert (R/'src/layout_full.py').read_text()==a.replace('len(ids)<2048','len(ids)<=4096').replace('generation_prompt=True))','generation_prompt=True),verbose=False,truncation=False)')
 pin=old(L,'inputs/reference.json')
 assert save('inputs/reference.json',pin)==sha(L/'inputs/reference.json')
 prior=old(L,'protocol.json')
 assert prior['definition']==read('inputs/definition.json')
 w,c=reference();oldcode=old(L,'src/analysis.py',False).read_text()
 cur=(R/'src/readout.py').read_text()
 assert oldcode[oldcode.index('def vector'):oldcode.index('def stats')] in cur
 assert oldcode[oldcode.index('def reference'):oldcode.index('def main')] in cur
 assert "t['w']=float((weight*vector(a,codes['Y']+codes['N'])).mean())"in cur and "t['w']=float((weight*vector(a,codes['Y']+codes['N'])).mean())"in oldcode
 ix=read('inputs/F.json');fis=read('checks/native-fingerprints.json')
 assert fis.keys()==ix.keys()==old(Q,'checks/request-index.json').keys()
 seen=set();sh=[];units=batches(ix)
 for b in units:
  t=split([ix[j]for j in b])
  z=steps(t);assert z[1]<=5120;sh.append(list(z))
  for i,k in enumerate(b):
   ids=[t[0][0]+t[1][i]+t[2][j] for j in [2*i,2*i+1]]
   h=[digest(canon(v))for v in ids]
   assert h==fis[k]==ix[k]['physical'] and set(h).isdisjoint(seen)
   seen.update(h)
   assert all(len(q)<=4096 for q in ids)
   assert len(ids[0])==len(ids[1])and [(a,b)for a,b in zip(*ids)if a!=b]==[tuple(prior['definition']['switch'])]
 assert len(seen)==834 and len(sh)==53 and sum(b for a,b in sh)==193031
 order=[k for b in units for k in b]
 witnesses={'P%03d'%(j*25):order[j*104]for j in range(5)}
 assert len(set(witnesses.values()))==5 and len(ix[witnesses['P100']]['pre'])>2048
 tests=[]
 for m,u,z,r in [(132,(5,0),(6,0),'STOP_INSTRUMENT'),(133,(5,0),(5,0),'DIRECTION_SUPPORTED_REVIEW_ONLY'),(139,(5,0),(4,0),'NO_JOINT_SUPPORT'),(139,(4,0),(5,0),'NO_JOINT_SUPPORT'),(139,(5,0),(1,1),'NO_JOINT_SUPPORT')]:
  assert predicate(m,*[dict(gained=a,lost=b)for a,b in [u,z]])==r
  tests.append(r)
 q=np.random.default_rng(42).normal(size=(2,128256)).astype('f')
 q1=q.copy();q1[:,c['Y']+c['N']]=.002
 assert score_row(q1,w,c)['w']==score_row(q,w,c)['w']
 assert abs(score_row(q,w,c)['w']-score_row(q+3,w,c)['w'])<1e-7
 save('checks/static.json',dict(tests=n+len(tests)+2,seen=len(seen),without_response_tokens=True,nonidentical_prompts=1,raw_offset='after assistant',padding_by_batch=sh,reference=digest(w.tobytes()),no_optimization=True))
 save('checks/F-binding.json',dict(witness=witnesses,definition=rec['definition'],layout=rec['layout'],units=save('inputs/batches.json',units)))
 return prior,digest(w.tobytes()),sh,witnesses
if __name__=='__main__':
 assert not (R/'protocol.json').exists() and not list((R/'raw').iterdir())
 prior,wt,sh,wit=review()
 out={k:prior[k]for k in ['max_cores','precision','deterministic','device','no_protected','training','draft_generation','no_external','witness_max_logit_diff','witness_max_L_diff','definition']}
 allfiles={str(p.relative_to(R)):sha(p) for prefix in ['src','inputs','checks']for p in (R/prefix).iterdir()if p.is_file()}
 for k in ('ADMISSION','CAPACITY','DECISION'):
  p=A/(k+'.md');allfiles[str(p)]=sha(p)
 out.update(bindings=allfiles,origins=orig[L],reference_sha256=wt,runner='choice',batch_shapes=sh,witness=wit,
  items=417,unique_positions=834,weight_and_identity_inputs=0,descriptive_only=True,roles_join_after_seal=True,
  primary='BH vs B priority AND native signed pass/fail',score='same 2 by 128244 coordinates without Y/N, unchanged from prose',
  threshold=133,n=139,primary_n=86,require_positive_gains=True,exact_one_sided_upper=.05,
  resolution='unreadable/tie no credit, separately fall back to B',risk='R strictly above exemplar, else preserve; also report 14 slots')
 pk=save('protocol.json',out)
 save('freeze.json',dict(sha256=pk,utc=now(),raw_empty=True,bindings=len(allfiles)))
 assert protocol()==out;print(pk,wt,len(sh),out['witness_max_L_diff'],out['witness_max_logit_diff'])
