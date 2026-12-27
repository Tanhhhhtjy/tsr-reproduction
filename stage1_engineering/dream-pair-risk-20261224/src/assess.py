"""No inference. Aggregate an already sealed scalar score per question/response fingerprint."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
import argparse,hashlib,json,os,sys,math
assert __debug__ and sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
here=Path(__file__).resolve().parents[1]
files=here/'checks'
def digest(raw):return hashlib.sha256(raw).hexdigest()
def checked(p,h):
 raw=p.read_bytes()
 if digest(raw)!=h:raise ValueError('sha256')
 return raw
def identity(q,ans):
 return digest(b'dream-pair-risk-20261224\0'+bytes.fromhex(q)+bytes.fromhex(ans))
def unique(pairs):
 items={}
 for k,v in pairs:
  if k in items:raise ValueError('duplicate id')
  if type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=5:raise ValueError('score outside [0,5]')
  items[k]=v
 return items
def merge(raw,keys):
 obj=json.loads(raw,object_pairs_hook=unique)
 if type(obj)!=dict or obj.keys()!=keys:raise ValueError('need every unique id')
 return obj
def quota(dataset):
 hist=Counter(x for x,v in dataset)
 left=14;al={}
 for key,n in sorted(hist.items(),reverse=True):
  al[key]=Fraction(min(n,left),n)
  left=max(0,left-n)
 assert left==0
 vals={z:sum((al[x]for x,v in dataset if z==v),Fraction()) for z in ('reverse','forward','open')}
 assert sum(vals.values())==14
 u=[x for x,v in dataset if v=='reverse'];w=[x for x,v in dataset if v=='forward']
 auc=Fraction(sum(1+(a>b)-(a<b) for a in u for b in w),2*len(u)*len(w))
 return {k:dict(exact=str(y),value=float(y))for k,y in dict(**vals,auc=auc).items()}
def aggregate(values,index):
 # Read no outcome before score digest, schema and all expected bindings check out.
 src=here.parent/'dream-opportunity-20261216/private/links.json'
 docs=json.loads(checked(src,'db704ead945340974627e2086a9c0c27c2753e379653291d0123b0fa09fc28e1'))
 rows=json.loads(checked(files/'coded.json',CODING))
 order=sorted((q for q,v in docs.items()if 'R'in v['tags']),key=int)
 seen=set();out={}
 for s in ('H','B'):
  axes={'pos':[],'neg':[]}
  for num,i in enumerate(order):
   z=docs[i]
   for side,a in [('pos',s),('neg','R')]:
    rid=identity(z['q'],z['tags'][a]);seen.add(rid)
    assert index[rid]=={'question_sha256':z['q'],'answer_sha256':z['tags'][a]}
    risk=values[rid]*(-1 if side=='pos'else 1)
    axes[side].append((risk,rows[s][num]['y']))
  out[s]={side:quota(v)for side,v in axes.items()}
 assert len(seen)==417 and seen==values.keys()
 return out
def run(path,h):
 check=checked(path,h)
 index=json.loads(checked(files/'request-index.json',INDEX))
 vals=merge(check,index.keys())
 measures=aggregate(vals,index)
 return dict(input_sha256=h,descriptive_only=True,topics=139,unique_directions=len(vals),per_list=14,measures=measures)
CODING='e45b092ecd9913a991ed3ea5da9a1661dc47e2a8abd3b35010cbecabb2be635d'
INDEX='651729dee7f50169e100a06e3c057de10932f12351ab45859b97704df895c297'
if __name__=='__main__':
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('scores',type=Path);a.add_argument('sha256')
 args=a.parse_args()
 print(json.dumps(run(args.scores,args.sha256),sort_keys=True,indent=1,ensure_ascii=False))
