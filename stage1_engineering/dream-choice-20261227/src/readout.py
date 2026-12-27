"""Fixed, full-vocabulary transfer check. Requires finished seals; no fitting or selective deletion."""
import pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
from metric import *
def vector(a,ignore):
 x=a.astype(np.float64).copy()
 keep=np.ones(x.shape[1],dtype=bool);keep[ignore]=False
 x=x[:,keep]
 return x-x.mean(axis=1,keepdims=True)
def get_reference(ref,ignore):
 out=0.
 for d in ref.values():
  for w in 'AB':
   for i,(sub,folder) in enumerate([(U,'B'),(V0,'D')]):
    row=old(sub,'raw/%s/%s.npy'%(folder,d[w][i]),False)
    arr=np.load(row,allow_pickle=False);assert arr.shape==(2,128256)and arr.dtype==np.float32
    out=out+(1 if 'AB'[i]==w else -1)*vector(arr,ignore)
 return out/(2*len(ref))
def reference():
 codes=read('inputs/definition.json')['codes']
 weight=get_reference(read('inputs/reference.json'),codes['Y']+codes['N'])
 assert weight.shape==(2,128244)and np.isfinite(weight).all()
 assert digest(weight.tobytes())==old(S,'summary.json')['weight_hash']
 return weight,codes

def score_row(a,weight,codes):
 t=pair(a,codes)
 t['w']=float((weight*vector(a,codes['Y']+codes['N'])).mean())
 assert math.isfinite(t['w']+t['s'])
 return t
def measure_valid(t):
 return t['valid'] and t['fail_q']['valid'] and t['pass_q']['valid']
def predicate(n,d1,d2):
 if n<133:return 'STOP_INSTRUMENT'
 if all(x['gained']>x['lost']and upper(x['gained'],x['lost'])<=.05 for x in (d1,d2)):
  return 'DIRECTION_SUPPORTED_REVIEW_ONLY'
 return 'NO_JOINT_SUPPORT'
