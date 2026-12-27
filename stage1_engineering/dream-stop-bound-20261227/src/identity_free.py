"""Numerical control using one fixed rule, independent of candidate role or question."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from archives import *
import numpy as np
def check0():
 r=frozen(I,'checks/footprint.json')
 mf=F.parent/'run-files-sha256.json'
 bind(mf,r['input_hashes'][str(mf.relative_to(P))])
 code=F.parent/'env/lib/python3.10/site-packages/trl/trainer/dpo_trainer.py'
 bind(code,r['input_hashes'][str(code.relative_to(P))])
 lines=code.read_text().splitlines()
 terms=['if self.loss_type == "sigmoid":','-F.logsigmoid(self.beta * logits) * (1 - self.label_smoothing)',
   'all_logps = per_token_logps.sum(-1)','per_token_logps[~loss_mask] = 0','chosen_logratios - rejected_logratios']
 loc={t:[j for j,v in enumerate(lines,1)if t in v]for t in terms}
 assert all(loc.values()),[k for k,v in loc.items()if not v]
 track={}
 for k in ('Mf0','M1','Mf1'):
  config='logs/'+k+'.log';f=F/config;bind(f,data(mf)[config])
  cols=['loss_type=sigmoid,','beta=0.1,','label_smoothing=0.0,','f_divergence_type=FDivergenceType.REVERSE_KL,',
   'reference_free=False,','sync_ref_model=False,','rpo_alpha=None,','max_length=2048,','use_weighting=False,']
  l=f.read_text(errors='ignore').splitlines()
  track[k]={c:l.index(c)+1 for c in cols if c in l}
  assert len(track[k])==len(cols),(k,set(cols)-set(track[k]))
 return dict(confirmed=track,scoring_lines=loc)
def read_end():
 seats=frozen(Y,'inputs/mapping.json')
 lay=frozen(Y,'inputs/layouts.json')
 manifest=frozen(Y,'raw/M1.json')
 assert frozen(Y,'checks/read-seal.json')['M1']==sumfile(Y/'raw/M1.json')
 ll={}
 for item in manifest['rows']:
  sid=item['id'];ordered=lay[sid]['candidates'];file=frozen(Y,'raw/M1/'+sid+'.npz',False)
  assert item['archive']==sumfile(file)
  with np.load(file,allow_pickle=False)as file0:raw=file0['log'].astype('d')
  assert len(raw)==item['scored']
  cursor=0;end={}
  for d,w in zip(item['answers'],ordered,strict=True):
   k=w['answer'];s=w['suffix']
   assert s[-3:]==[128001,198,128001] and 128001 not in s[:-3]
   assert d['answer']==k and k not in end and len(s)==d['n']
   a=raw[cursor:cursor+len(s),2]
   assert abs(math.fsum(a)-d['logp'])<1e-9 and np.isfinite(a).all() and max(a)<=0
   end[k]=float(a[-1]);cursor+=len(a)
  assert len(end)==2 and len(raw)==cursor
  # Each numerical operation below is applied to every response before mapping the slots.
  delta={k:2*x-x for k,x in end.items()}
  rec=seats[sid];c=rec['H'];r=rec['R']
  margin=.1*(delta[c]-delta[r]);loss=math.log1p(math.exp(-margin))
  ll[sid]=dict(source='M0' if rec['source']=='M0'else'M1',chosen=end[c],rejected=end[r],
    loss=loss,margin=margin,gain=math.log(2)-loss)
 assert len(ll)==len(seats)==139
 return ll
def summary(ll):
 out={}
 for k,n in [('all',139),('M0',94),('M1',45)]:
  group=np.asarray([[ll[u][v]for v in ['margin','loss','gain','chosen','rejected']]for u in sorted(ll,key=int) if k=='all'or ll[u]['source']==k])
  assert group.shape==(n,5)
  m,l,g,c,r=group.T
  def interval(y):
   ids=np.random.default_rng(20261227).integers(0,n,size=(20000,n),dtype='i8')
   return np.quantile(y[ids].mean(1),[.025,.975]).tolist()
  out[k]=dict(n=n,gain=float(g.mean()),loss=float(l.mean()),improved=int(sum(m>0)),unchanged=int(sum(m==0)),worse=int(sum(m<0)),
   median_gain=float(np.median(g)),boot95=interval(g),mean_logprob=dict(chosen=float(c.mean()),rejected=float(r.mean())),
   margin=float(m.mean()),positive_mass_lost_positions=int(np.sum(group[:,-2:]<0)),
   source_only='after first EOS and newline',zeros=int(np.sum(group[:,-2:]==0)),min_logp=float(group[:,-2:].min()),max_logp=float(group[:,-2:].max()))
 return out
if __name__=='__main__':
 log=check0()
 ll=read_end();z=summary(ll)
 out=dict(method='p2',groups=z,origin=put('checks/numeric-bind.json',pins),rows=put('checks/fixed139.json',ll),
    code=sumfile(Path(__file__)),log=log)
 print(put('checks/no-role.json',out))
 for k,v in z.items():print(k,v['gain'],v['boot95'],v['improved'],v['unchanged'],v['zeros'],v['mean_logprob'])
