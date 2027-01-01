"""Small CPU-only readers. No connections and no GPU imports are needed."""
import sys,time,os,math,json,datetime,statistics,random
from pathlib import Path
POST=Path(__file__).resolve().parent
sys.path[:0]=[str(POST.parent/'src'),str(POST.parent/'run_src')]
from bound import *
cpu()
import numpy as np
import scoring as sc
import recount as second
V=D/'verification'
def seal(v):
 return file(v)
def eligible(st):
 protocol()
 a=read(seal_path(st));assert a['protocol']==PROT and a['stage']==st
 return a
def gen(name):
 if name in CONTROL:
  f=OLD/'results/gen'/f'{name}.jsonl'
  assert file(f)==read(D/'freeze.json')['external'][str(f)]
  r=list(rows(f));assert len(r)==1600 and all(t['actor']==name and th(t['text'])==t['output_sha256'] for t in r)
  return r
 assert name in MODELS
 r=list(rows(O/'gen'/f'{name}.jsonl'));assert len(r)==1600==len({t['key']for t in r})
 return r
def results_by(name,dataset):
 z=gen(name)
 out=[a for a in z if a['dataset']==dataset]
 assert len(out)=={'open':459,'IFEval':541,'GSM8K':600}[dataset]
 return out
def index_rows(actor):
 seen={}
 z=eligible('student' if actor in MODELS else actor)
 for f,k in z['parts'].items():
  p=D/f
  if p.parent.parent.name!=actor:continue
  assert file(p)==k
  t=read(p);assert t['protocol']==PROT and t['actor']==actor and t['rank']==int(p.parent.name)
  for v in t['rows']:
   key=v['key']
   assert key not in seen and UIDS[t['rank']]==v['uuid']and v['weights']==model_pin(actor)
   check_slot(v,actor)
   seen[key]=v
 return seen
def norm(t):
 from fractions import Fraction
 return str(Fraction(t.strip().translate(str.maketrans('−','-',', '))))
def cardmeta(rows_):
 return {n:dict(steps=read(weights(n)/'finished.json')['steps'],sha256=model_pin(n))for n in rows_}
def bootstrap_pair(outcome,true_n,weights=None,denoms=None,draws=10000):
 # outcome: seed-by-question signed deltas or absolute marks, with prompt as block.
 assert np.shape(outcome)[1]==true_n
 vals=np.array(outcome,dtype=np.float64).mean(0)
 if denoms is None:denoms=np.ones(true_n)
 denoms=np.array(denoms,dtype='f8')
 rng=np.random.Generator(np.random.PCG64(20261231));sim=[]
 for i in range(0,draws,100):
  ind=rng.integers(true_n,size=(min(100,draws-i),true_n))
  sim.extend(vals[ind].sum(1)/denoms[ind].sum(1))
 return dict(point=float(vals.sum()/denoms.sum()),ci95=np.quantile(sim,[.025,.975]).tolist())

ALL=CONTROL+MODELS
def checked_old(k):
 f=OLD/k
 assert file(f)==read(K/'reuse.json')['files'][k]
 return f
def source_result(model,folder):
 assert model in ALL
 return checked_old('results/'+folder+'/'+model+'.jsonl') if model in CONTROL else O/folder/(model+'.jsonl')
def old_panels():
 return read(checked_old('verification/benchmark-stats.json'))['per_model']
