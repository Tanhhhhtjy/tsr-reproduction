import sys,importlib.util,os,collections,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from paired import paired
old=E/'dream-check-20261215-archive';f=old/'src/choose.py'
assert hfile(f)=='4a0db917f5d44c24575626ce6201d63a6424efd9e5e465570168bcee95d61706' and hfile(old/'SHA256SUMS')=='7a569c482fde0ec4ef00745b6f0d7121b275fd2e3a98d637c3ca22397d25070f'
spec=importlib.util.spec_from_file_location('prior',f);prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
d=read(R/'rows.json');frame=read(R/'private/initial.json')
base=read(old/'choices.json');assert len(base)==57
out={};choice={}
for model,name,main in [('M1','scratch','P'),('Mf1','scratchF','FP')]:
 raw={z['id']:z['text'] for z in read(receipt(name))['rows']}
 choice[model]={}
 for i,v in d.items():
  text=raw[i];r=frame[i]
  scores={u:prior.dice(r['q'],text,r[u]) for u in 'BH'}
  m='H' if scores['H']>scores['B'] and v['proposal'][model]['usable'] else 'B'
  choice[model][i]=dict(pick=m,B=str(scores['B']),H=str(scores['H']),used=v['proposal'][model]['usable'])
 for p in ['extension','old']:
  keys=[i for i,v in d.items() if v['panel']==p]
  m0=[choice[model][i]['pick'] for i in keys]
  your=[d[i]['choice'][main] for i in keys]
  mine=[int(d[i]['votes'][side]=='YY') for i,side in zip(keys,m0)]
  theirs=[int(d[i]['votes'][side]=='YY') for i,side in zip(keys,your)]
  z=dict(n=len(keys),text=sum(mine),semantic=sum(theirs),same=sum(x==y for x,y in zip(m0,your)),compare=paired(theirs,mine),h_choice_text=m0.count('H'),h_choice_semantic=your.count('H'))
  for zkey,mask in [('one_confirmed',lambda r:sum(r['votes'][k]=='YY' for k in 'BH')==1),('opposite_definitive',lambda r:{r['votes'][k] for k in 'BH'}=={'YY','NN'})]:
   sel=[j for j,i in enumerate(keys) if mask(d[i])]
   z[zkey]=dict(n=len(sel),semantic=sum(theirs[j] for j in sel),text=sum(mine[j] for j in sel))
  out.setdefault(model,{})[p]=z
  if p=='old':
   z['old_with_current_votes']=sum(d[i]['votes']['H' if base[i]['two']=='D1' else 'B']=='YY' for i in keys)
   z['old_with_former_votes']=sum(d[i]['archived']['H' if base[i]['two']=='D1' else 'B']=='YY' for i in keys)
def partition(p,method):
 groups=collections.defaultdict(collections.Counter)
 for i,v in d.items():
  if v['panel']!=p:continue
  key=v['policy']['M1']['H'][method]['state']
  g=groups[key];pick=v['choice'][method]
  g.update(n=1,single_pass=v['votes'][pick]=='YY',both_approved=v['votes']['B']==v['votes']['H']=='YY',both_poor=v['votes']['B']==v['votes']['H']=='NN',pair_known='R' in v['votes'],strict_proxy=(v['votes'][pick]=='YY' and v['votes'].get('R')=='NN'))
 return groups
om={p:{m:partition(p,m) for m in 'PD'} for p in ['old','extension']}
write(R/'checks/lex-choices.json',choice)
write(R/'text-control.json',dict(methods=out,states=om,rows=hfile(R/'rows.json'),code=hfile(Path(__file__)),original=hfile(f),preplan=hfile(R/'checks/text-control.sha256')))
print(out['M1']['extension'])

