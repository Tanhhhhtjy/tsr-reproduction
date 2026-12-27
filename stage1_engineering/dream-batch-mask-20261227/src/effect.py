"""No fit. Logistic loss at archived weights with different scoring masks."""
import sys,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bindings import *
sign=lambda x:(x>0)-(x<0)
loss=lambda x:math.log1p(math.exp(-x))
def summaries(data):
 totals={}
 for option in ['single','four','rank','random4','through_eos']:
  q=['drop','changed','gap','abs_diff','loss','loss_delta','worse','better','positive','flips','positive_to_negative','negative_to_positive']
  sums={k:[]for k in q}
  for r in data:
   m=r['margin'][0];base=loss(m)
   if option=='through_eos':w=[(0,r['visible'],1.)]
   elif option=='random4':w=[(k,t,v/sum(r['counts']))for k,(t,v)in enumerate(zip(r['margin'],r['counts'])) if v]
   else:w=[(r[option],r['margin'][r[option]],1.)]
   for k,t,p in w:
    for key,z in zip(q,(k!=0,abs(t-m)>1e-10,t,abs(t-m),loss(t),loss(t)-base,loss(t)>base,loss(t)<base,
        t>0,sign(t)!=sign(m),m>0>t,m<0<t),strict=True):
     sums[key].append(float(z)*p)
  totals[option]={k:math.fsum(t)/(len(data)if k in ['gap','abs_diff','loss','loss_delta']else 1)for k,t in sums.items()}
 lo=[];hi=[];spread=[];crossing=0;possible=0;nontrivial=0
 for r in data:
  s=[v for j,v in enumerate(r['margin'])if r['counts'][j]]
  crossing+=int(min(s)<0<max(s))
  possible+=int(any(r['counts'][1:]))
  nontrivial+=int(max(s)-min(s)>1e-10)
  lo.append(loss(max(s)));hi.append(loss(min(s)));spread.append(max(s)-min(s))
 return dict(n=len(data),tables=totals,can_drop=possible,can_move=nontrivial,can_flip=crossing,
             loss_per_row_min_averaged=statistics.mean(lo),loss_per_row_max_averaged=statistics.mean(hi),
             max_within_pair_margin_range=max(spread),mean_within_pair_margin_range=statistics.mean(spread))
def main():
 f=read('checks/actual.json');assert f['verified']and f['predictions']==h('checks/masks.json')
 assert read('checks/masks.json')['blocks']==h('checks/blocks.json')
 blocks=read('checks/blocks.json')['Mf1']
 loc={str(row['i']):row['position']for row in group()['Mf1']}
 rec=monitored();out0={}
 for i,x in rec.items():
  j=loc[i];z,u=divmod(j,32);m=x['m']['full']
  base,final=x['tail_logp']['M1'],x['tail_logp']['Mf1']
  dh,dr=[.1*(end[1]-start[1])for start,end in zip(base,final)]
  assert abs(dh-dr-x['m']['last'])<1e-10
  # mask index = chosen missing + 2*rejected missing.
  ms=[m,m-dh,m+dr,m-dh+dr]
  q=blocks[z]
  hist=q['random4'][0][u]
  variants=dict(single=0,four=q['four'][0][u],rank=q['rank'][0][u])
  assert hist[variants['four']] and hist[variants['rank']]
  out0[i]=dict(position=j,step=z+1,source=x['origin'],complete=x['complete'],margin=ms,
               totals_removed=[dh,dr],visible=x['m']['live'],counts=hist,**variants)
 assert len(out0)==139
 groups={'all':list(out0.values()), 'clean':[r for r in out0.values()if r['complete']]}
 for c in ['Mi','M0']:groups[c]=[r for r in out0.values()if r['source']==c]
 answer={k:summaries(items)for k,items in groups.items()}
 out1=dict(results=answer,independent_partner_extrema_not_jointly_attainable_by_default=True,rows=out('checks/counterfactual139.json',out0),
         raw=h('checks/actual.json'),inputs=pins,source=h(Path(__file__)),no_model_invoked=True)
 print(out('checks/effect.json',out1));x=answer['all'];print({k:v for k,v in x.items()if k!='tables'})
 for k,v in x['tables'].items():print(k,{a:round(b,6)for a,b in v.items()})
if __name__=='__main__':main()
