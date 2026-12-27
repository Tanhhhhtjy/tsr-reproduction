"""Double precision log scoring on the archived BF16 vocabulary rows, no model loading."""
import sys,itertools,math,numpy as np,statistics,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
C=collections.Counter
def dist(seq):
 z=sorted(seq);return dict(n=len(z),avg=statistics.mean(z),min=z[0],median=statistics.median(z),max=z[-1])
def correct(ds,w):
 items={i:('B' if x>0 else 'H' if x<0 else 'tie') for i,x in ds.items()}
 d={}
 for k in ('n','r','t','nr'):
  z=[i for i in items if i[2] in k]
  d[k]=dict(n=len(z),tie=sum(items[i]=='tie' for i in z),B=sum(items[i]=='B' for i in z),abs_margin=dist([abs(ds[i]) for i in z]))
  if k!='t':d[k].update(right=sum(items[i]==w[i]['correct'] for i in z),wrong=sum(items[i] not in ('tie',w[i]['correct']) for i in z),both=sum(items[i]==w[i]['correct'] and items[i[:-1]+'1']==w[i[:-1]+'1']['correct'] for i in z if i[-1]=='0'))
 return d
def compare(table,fixture):
 out={};margins={};perm=[''.join(m) for m in itertools.permutations('FSN')]
 for k in perm:
  labels=C();top=C();same=C()
  rows=[v for (i,o,m),v in table.items() if m==k]
  assert len(rows)==72
  for z in rows:
   labels[z['winner']]+=1;top[z['branch']]+=1;same[z['common']]+=1
  margins[k]={i:(table[i,'BH',k]['diff']-table[i,'HB',k]['diff'])/2 for i in fixture}
  out[k]=dict(common_exact=same[True],vocab_branch=top,string=labels,first_option_string=labels[k[0]],first_option_branch=top[k[0]],diff=dist([e['diff'] for e in rows]),after_swap=correct(margins[k],fixture),abstain_on_equal=sum(table[i,o,k]['winner']=='N' for i in fixture if i[2]=='t' for o in ('BH','HB')))
 extra={}
 for x,y in [('FSN','SFN'),('FNS','SNF')]:
  v=[(table[i,o,x],table[i,o,y]) for i in fixture for o in ('BH','HB')]
  shifts=[a['diff']-b['diff'] for a,b in v]
  extra[x+'-'+y]=dict(shifts=dist(shifts),positive=sum(z>0 for z in shifts),negative=sum(z<0 for z in shifts),both_prefix=sum(a['common'] and b['common'] for a,b in v),branch_flow=C(a['branch']+b['branch'] for a,b in v),string_flow=C(a['winner']+b['winner'] for a,b in v),sign_flip=sum(a['diff']*b['diff']<0 for a,b in v))
 avg={i:sum(d[i] for d in margins.values())/6 for i in fixture}
 stats=correct(avg,fixture);pairs=[f'c{j}{k}' for j in range(6) for k in 'nr']
 distrob=C()
 for assignments in itertools.product((1,-1),repeat=len(pairs)):
  right=sum(avg[k+'0']*s>0 for k,s in zip(pairs,assignments))+sum(avg[k+'1']*s<0 for k,s in zip(pairs,assignments))
  distrob[str(right)]+=1
 p=sum(v for k,v in distrob.items() if int(k)>=stats['nr']['right'])/4096
 return dict(details=out,order_effect=extra,average=stats,flip_reference=dict(counts=distrob,prob=p),margins=margins,combined=avg)
def main():
 doc=protocol();f=receipt('read');t=read(f)
 assert t['protocol']==hfile(R/'protocol.json') and t['n']==len(t['rows'])==432
 assert t['controls']['repeat'] and t['controls']['no_future_leak']
 z=read(R/'resource-ledger.json')
 assert [s['sha256'] for s in z['leases'] if s['status']=='SEALED']==[hfile(f)]
 items=read(R/'inputs/layouts.json');w=read(R/'inputs/fixtures.json')
 table={};top0=doc['common'];branches=doc['branches']
 for j,s in enumerate(t['rows']):
  path=R/'raw'/s['batch'];e=items[j]
  assert s['index']==j and s['row']==j%6 and s['prefix_hash']==e['sha']
  if j%6==0:
   fh=hfile(path);batch=np.load(path,allow_pickle=False)
   assert batch.dtype==np.uint16 and batch.shape[:2]==(6,5)
  assert fh==s['pin']
  a=(batch[j%6].astype(np.uint32)<<16).view(np.float32).astype(np.float64)
  assert np.isfinite(a).all() and list(a.argmax(1))==s['top']
  l=a-a.max(1,keepdims=True);l-=np.log(np.exp(l).sum(1,keepdims=True))
  lp={k:float(sum(l[3+q,col] for q,col in enumerate(ids))) for k,ids in branches.items()}
  best=max(lp,key=lp.get)
  if list(lp.values()).count(lp[best])>1:best='tie'
  assert abs(lp['F']-lp['S']-float(a[3,35913]-a[3,69795]))<1e-10
  item=dict(common=s['top'][:3]==top0,lp=lp,diff=float(a[3,35913]-a[3,69795]),winner=best,branch=next((k for k,ids in branches.items() if s['top'][3]==ids[0]),'other'),prefix_mass=[math.exp(l[q,c]) for q,c in enumerate(top0)])
  table[e['i'],e['order'],e['menu']]=item
 assert len(table)==432
 data=compare(table,w);base=data['details']['FSN']
 ok=base['common_exact']==72 and base['vocab_branch'].get('F')==72
 write(R/'raw/derived.json',{'|'.join(k):v for k,v in table.items()})
 stats=dict(protocol=hfile(R/'protocol.json'),posthoc=True,sha=hfile(f),readouts=hfile(R/'raw/derived.json'),baseline_verified=ok,prefix_reproduced_all=all(v['common_exact']==72 for v in data['details'].values()),contents=data,gpu_seconds=z['seconds'],external_api=0,training=0,route='DIAGNOSTIC_ONLY' if ok else 'INSTRUMENT_UNVERIFIED')
 write(R/'summary.json',stats);print(ok,stats['prefix_reproduced_all'],stats['contents']['average']['nr'],stats['contents']['flip_reference'])
 for k,v in data['details'].items():print(k,v['common_exact'],v['vocab_branch'],v['string'],v['after_swap']['nr']['right'])
if __name__=='__main__':main()
