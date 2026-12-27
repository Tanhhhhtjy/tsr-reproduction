"""Two selection rules with no access to labels. Outcomes use all archived single and pair votes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
N=2450
U=math.lcm(*range(1,15))
D=N*U
METHODS=('H','B','mix','both')
SLICE=('all','M0','Mi','overlap_removed')
SIZES={'H':[(7,0)],'B':[(0,7)],'mix':[(3,4),(4,3)],'both':[(7,7)]}
def draws(k):
 return [b+h for m,n in SIZES[k] for h in itertools.combinations(range(7),m) for b in itertools.combinations(range(7,14),n)]
options={k:draws(k)for k in METHODS}
def weights(r,supply,prior):
 names={v:k for k,v in r['ids'].items()}
 arr=supply['H']+supply['B']
 assert all(x['slot']==i%7 for i,x in enumerate(arr)) or all(x['slot']==i%7+1 for i,x in enumerate(arr))
 allowed={j:names[x['answer']]for j,x in enumerate(arr)if x['reason']=='eligible' and x['score']==5}
 need={i for i in range(7) if arr[i]['answer']==r['ids']['R']} if r['origin']=='Mi' else set()
 assert bool(need)==(r['origin']=='Mi')
 allw={t:{}for t in ('fixed','paid')}
 for key in METHODS:
  z={t:{k:Counter() for k in ('first','uniform')}for t in allw}
  y=0;u=0;valid=0;length=len(options[key])
  for subset in options[key]:
   slots=[allowed[j]for j in subset if j in allowed]
   if not slots:continue
   valid+=1
   f=slots[0];q=U//len(slots)
   y+=int(r['d'][f]['single']=='Y')
   u+=q*sum(r['d'][x]['single']=='Y'for x in slots)
   for t in allw:
    if t=='paid' and need and need.isdisjoint(subset):continue
    z[t]['first'][f]+=U
    for item in slots:z[t]['uniform'][item]+=q
  before=prior[key]
  assert (y,u,length,valid)==tuple(before[a] for a in ('selected','random_units','draws','valid'))
  for t in allw:
   for mode in z[t]:
    allw[t][key+'_'+mode]={x:w*(N//length) for x,w in z[t][mode].items()}
   assert sum(z[t]['first'].values())==sum(z[t]['uniform'].values())
 return allw
def rows_for(r,weight):
 events={'support':{},'reverse':{}}
 for x in weight['both_uniform']:
  for side,pos,neg in (('support',x,'R'),('reverse','R',x)):
   if r['d'][pos]['single']!='Y' or r['d'][neg]['single']!='N': continue
   v=r['votes'].get(pos+'>'+neg)
   if v is None:events[side][x]='?'
   elif all(z!=None and z>0 for z in v):events[side][x]='1'
 assert not set(events['support'])&set(events['reverse'])
 out={}
 for side,d in events.items():
  for rule,weightmap in weight.items():
   a=sum(weightmap.get(x,0)for x,t in d.items()if t=='1')
   b=sum(weightmap.get(x,0)for x,t in d.items()if t=='?')
   out[side+' '+rule]=[a,a+b]
  for c,b in [('mix_first','H_first'),('mix_uniform','H_uniform'),('both_uniform','both_first'),('both_uniform','H_first')]:
   terms={x:weight[c].get(x,0)-weight[b].get(x,0)for x in d}
   fixed=sum(w for x,w in terms.items()if d[x]=='1')
   more=[w for x,w in terms.items()if d[x]=='?']
   out[side+' '+c+' minus '+b]=[fixed+sum(min(0,w)for w in more),fixed+sum(max(0,w)for w in more)]
 for k,w in weight.items():
  n=sum(w.values())
  out['can_pick '+k]=[n,n]
  q=out['support '+k];b=out['reverse '+k]
  out['ambiguous_pick '+k]=[n-q[1]-b[1],n-q[0]-b[0]]
  assert 0<=out['ambiguous_pick '+k][0]<=n<=D
 return out
def main():
 pin(A/'CHOICE.md','fa8561a59ba98854fdf723f7e59034ba8a2724e9f18dbaa04bf3b2130b4afd27')
 raw=old('supply','rows.json');prior=old('supply','checks/selection-by-topic.json')
 data=get('checks/linked.json');out={};stats={}
 for i,r in data.items():
  w=weights(r,raw[i],prior[i])
  out[i]=dict(w=w,units={case:rows_for(r,z)for case,z in w.items()})
 for panel in SLICE:
  keys=[i for i,r in data.items()if panel=='all' or r['origin']==panel or (panel=='overlap_removed' and r['keep'])]
  stats[panel]={}
  for case in ('fixed','paid'):
   totals={name:[sum(out[i]['units'][case][name][t]for i in keys)for t in (0,1)]for name in out[keys[0]]['units'][case]}
   stats[panel][case]={key:[v/D for v in vv] for key,vv in totals.items()}
   for tag,ans in [('support','B_R'),('reverse','R_HB')]:
    if panel=='all':assert stats[panel][case][tag+' both_first']==[21,21]if tag=='support'else stats[panel][case][tag+' both_first']==[11,11]
 save('checks/selection.json',dict(unit=D,pins=records,rows_sha=save('checks/selection-rows.json',out),results=stats))
 for name,z in stats['all'].items():
  print(name)
  for k in z:
   if k.startswith('support ') or k.startswith('reverse '):print(k,*(round(t,4) for t in z[k]))
if __name__=='__main__':main()
