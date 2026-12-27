from pathlib import Path
import sys,ast
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from drive import idle
def main():
 assert not os.getenv('CUDA_VISIBLE_DEVICES') and not list((R/'raw').iterdir()) and not (R/'freeze.json').exists()
 assert hfile(A/'DECISION.md')=='da93d37c55f9cf9303ced2b847d4841207090847e98c4dad3a9e1382c21ec2b6'
 b=local('checks/binding.json')
 for p,v in b['sources'].items():assert hfile(P/p)==v,p
 for p,v in b['bindings'].items():assert hfile(R/p)==v
 assert hfile(R/'checks/assets.json')==b['asset']
 j=local('inputs/jobs.json');x=local('inputs/sequences.json');c=local('inputs/flips.json')
 assert len(x)==len(j)==1076 and set(x)==set(a['uid']for a in j)
 assert [a['phase']for a in j]==['control']*132+['bridge']+['development']*943
 for z in j:
  e=x[z['uid']]
  assert z['pin']==sha(canon(e)) and z['phase']==e['phase']
  assert sorted(e)==['ids','n0','phase','pos','targets']
  assert all(0<=a<128256 for a in e['ids']) and len(e['ids'])==len(e['pos'])
  assert e['pos']==sorted(set(e['pos'])) and e['pos'][0]==0 and max(e['pos'])<2048
  for t in e['targets']:
   assert t[:-1]==e['ids'][e['n0']:] and t[-1]<128000
 def pair(d):
  f=x[d['full']['uid']];m=x[d['blind']['uid']]
  assert f['pos']==list(range(len(f['ids'])))
  assert [f['ids'][j] for j in m['pos']]==m['ids']
  assert f['targets'][d['full']['index']]==m['targets'][d['blind']['index']]
  assert f['pos'][f['n0']-1:]==m['pos'][m['n0']-1:]
  removed=set(f['pos'])-set(m['pos'])
  assert len(removed) and removed==set(range(min(removed),max(removed)+1))
  if 'qspan' in d:assert sorted(removed)==list(range(*d['qspan']))
 for r in c.values():
  for side in 'AB':
   pair(r['A'][side]);pair(r['B'][side])
   assert r['A'][side]['blind']==r['B'][side]['blind'] and r['A'][side]['full']!=r['B'][side]['full']
   assert x[r['A'][side]['full']['uid']]['pos']==x[r['B'][side]['full']['uid']]['pos']
 legacy=old(H,'inputs/layouts.json')
 m=local('private/map.json')
 assert len(m)==697 and not b['layouts']['qfusion'] and not b['layouts']['afusion']
 for d in m:
  if 'archive' not in d['full']:pair(d)
  else:
   q=legacy[d['i']];v=next(f for f in q['candidates']if f['answer']==d['k'])
   blank=x[d['blind']['uid']]
   ids=q['prefix']+v['suffix'][:-4]
   left=len(q['prefix'])+d['body_offset']
   assert [ids[j] for j in blank['pos']]==blank['ids']
   assert sorted(set(range(len(ids)))-set(blank['pos']))==list(range(*d['qspan']))
   assert blank['pos'][blank['n0']-1]==left-1
   assert blank['targets'][d['blind']['index']]==v['suffix'][d['body_offset']:-3]
  assert d['body']==sha(canon(x[d['blind']['uid']]['targets'][d['blind']['index']]))
 u=local('private/rows.json')
 assert all(r['scored'] or len(set(v['grade']for v in r['items'] if v))<=1 for r in u)
 assert sum(r['case']=='cross' for r in u)==459 and sum(r['case']=='same' for r in u)==138
 assert sorted(v['ref'] for r in u if r['scored'] for v in r['items'])==list(range(697))
 assert gate({k:[1.,-1.] for k in c})['allow'] and not gate({k:[1.,1.] for k in c})['allow']
 assert not gate({k:[-1.,1.] if k.split('-')[0] in ('add','remain') else [1.,-1.] for k in c})['allow']
 assert not gate({k:[1.,-1.] if k.split('-')[0] in ('add','remain') else [0.,0.] for k in c})['allow']
 assert tail(4,0)>.05 and tail(5,0)<=.05
 assert idle((['0','u','A800','4','0'],set())) and not idle((['0','u','A800','4','0'],{123}))
 assert not idle((['0','u','A800','512','0'],set())) and not idle((['0','u','A800','4','2'],set()))
 # Guard against generation or training being introduced into the inference driver.
 for p in ['src/worker.py','src/drive.py']:
  tree=ast.parse((R/p).read_text())
  assert not any(isinstance(n,ast.Attribute) and n.attr in ['generate','train','backward','step','optim'] for n in ast.walk(tree))
 write('checks/preflight.json',dict(passed=True,archives=len(b['sources']),decision=hfile(A/'DECISION.md'),mechanical_pairs=128,
   identical_deleted_input_sources=64,merged_boundary_tokens=0,reused_M1=451,layout_checks=697,physical_positions='preserved',
   old_max_content_cut=0,denominators=[459,138],inactive_questions=597-123-71,fixed_masks=True,control_gate_tests=6,lease_tests=4,training=0))
 files=[A/'DECISION.md']+[R/p for p in b['bindings']]+[R/'src'/(s+'.py') for s in ['bind','base','freeze','worker','drive']]+[R/'checks'/(k+'.json') for k in ['preflight','assets','binding']]
 doc=dict(state='FROZEN',utc=utc(),plan=rel(A/'DECISION.md'),pins={rel(f):hfile(f) for f in files},
   model=rel(M),architecture='Llama 3.1 8B TSR M1 rebuild, per-token fp32 log probabilities, BF16 SDPA, fixed RoPE positions',phase_order=['paired single-token controls','one numerical bridge','paired archive diagnostic'],
   n_control=132,n_development=943,repeat=1,max_extra_full_bridge=1,
   control='Both 32-source families have more correct both ways than incorrect both ways, pooled exact one-sided p<=.05.',
   bridge='same target alignment, mean absolute token logp change below .25 nat and smaller than either one-token slide. One archived body with original padded batch against one compact input. Illustrative drift only.',
   score='mean(logp(y_t|user,prior)-logp(y_t|user tokens deleted,prior)) over answer body',ties='cross prefer B, fallback H; same first',
   requirement=dict(cross=['temporary_fallback_current','current','short','visible_logp'],same=['first','short','visible_logp'],all5='strict net positive in same 88',alternatives='report triple-token overlap, sign of length gap, type and uncertainty only',
                    positive='all primary comparisons in their panel net>0 and one-sided exact paired p<=.05, no threshold search',route='REVIEW_BOTH / CROSS_ONLY / SAME_ONLY / NO_SUPPORTED_SELECTION; prior dev only'),
   bootstrap=dict(reps=100000,method='paired questions, cross stratified by three prompt kinds, inverse empirical percentile',seed=20261222),
   training=0,external=0,new_answer=0,new_quality_votes=0)
 write('protocol.json',doc)
 write('freeze.json',dict(utc=utc(),sha256=hfile(R/'protocol.json'),before_inference=True))
 assert protocol()==doc
 print('frozen',canon(local('freeze.json')),canon(local('checks/preflight.json')))
if __name__=='__main__':main()
