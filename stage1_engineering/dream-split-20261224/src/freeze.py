import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
import ast
from readout import tests
def run():
 plan();tests()
 assert not list((R/'raw').iterdir())
 p=read('checks/preflight.json')
 assert p['ok'] and p['views']==128 and p['unique']==256 and p['overlap']==0
 v=old(W,'checks/design.json');engine=old(S,'protocol.json')['engine']
 assert v['practical_min']==22 and v['cost']['distinct_inputs']==256
 eff=check_assets()
 assert eff==read('checks/assets.json')
 mapping=[dict(source=r['source'],order=r['order'],candidates=r['candidates'],worlds=[dict(combined=x['combined'],split=x['split'])for x in r['worlds']])for r in read('private/cross.json')]
 save('inputs/routes.json',mapping)
 files=['inputs/jobs.json','inputs/routes.json','inputs/template.json','checks/preflight.json','checks/assets.json','private/cross.json','../../analysis/'+R.name+'/DECISION.md']
 for f in (R/'src').glob('*.py'):
  ast.parse(f.read_text());files.append(str(f.relative_to(R)))
 args=dict(state='FROZEN',decision=sha(A/'DECISION.md'),prior=orig[W],model=str(M.relative_to(P)),weights='same archived M1; no updates',engine=engine,device='Confirmed idle A800 else CPU FP32 + mask + shared exact prefix. One engine for both arms.',cpu_cores=18,witness_tol=.005,scope='development only, no private test problems or external calls',rank='first both arms >=122 readable of 128; each source all four worlds; split >=22 of 32 and exact one-sided McNemar favor split p<=.05; review only',unreadable='total loss, no imputation; unmatched values remain readable',limits={'joint':128,'split':64,'total':24576},seed=42,greedy=True,science_jobs=256,bindings={k:sha(R/k)for k in sorted(files)},labels_after='checks/pick-seal.json',extra_witness='CPU: one first-token check per batch against unpadded prompt, same argmax and max absolute difference <=0.005')
 h=save('protocol.json',args);save('freeze.json',dict(sha256=h,utc=now(),raw_empty=True))
 assert protocol()==args
 print(h)
if __name__=='__main__':run()
