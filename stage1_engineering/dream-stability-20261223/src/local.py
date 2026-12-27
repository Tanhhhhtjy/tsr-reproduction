"""Locked secondary: same-source YY versus NN, and localization at old problem coordinates."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import itertools,statistics
pinned_protocol()
sel=get('checks/choices.json');grades=old('supply','rows.json')
assert get('checks/lock.json')['predictions']==sha(R/'checks/choices.json')
precision=get('checks/exact.json')['window_discrepancies']
design=old('peer','checks/local-bound.json')['events'];previous=old('peer','checks/local.json')['events']
old_check=old('peer','checks/local-verification.json')
assert len(design)==len(previous)==43
hashes=old('history','inputs/layouts.json')
rows={};groups=defaultdict(lambda:defaultdict(list));local=[];byq={}
for i,f in sel.items():
 if not f['clean']:continue
 out={}
 for name in ('H','B'):
  labels={a['answer']:a['votes']for a in grades[i][name] if a['reason']=='eligible'and a['score']==5}
  assert set(labels)==set(f['views'][name+'_only'])
  p=[h for h,g in labels.items()if g=='YY'];n=[h for h,g in labels.items()if g=='NN']
  a=[]
  for h,k in itertools.product(p,n):
   v,u=f['values'][h],f['values'][k];gap=v['L']-u['L']
   scores={}
   for rule in ('excess','motion','body','more_likely','L','raw','expected'):
    signed=(v[rule]-u[rule])*(1 if rule in ('body','more_likely')else -1)
    scores[rule]=float(signed>0)+.5*(signed==0)
   a.append(dict(y=h,n=k,gap=gap,pick=scores,seen=h in f['seen']or k in f['seen']))
  out[name]=a
 both=out['H']+out['B']
 byq[i]=out
 for scope,u in [('B',out['B']),('H',out['H']),('both',both)]:
  for label,arr in [('all',u),('Yshorter',[v for v in u if v['gap']<0]),('Ylonger',[v for v in u if v['gap']>0]),('near',[v for v in u if abs(v['gap'])<=100]),('remove_H',[v for v in u if not v['seen']])]:
   if not arr:continue
   for rule in arr[0]['pick']:
    groups[scope+'/'+label][rule].append((len(arr),statistics.mean(v['pick'][rule]for v in arr)))
  short=[v for v in u if v['gap']<0];long=[v for v in u if v['gap']>0]
  if long and short:
   for rule in long[0]['pick']:
    groups[scope+'/balanced'][rule].append((len(short)+len(long),.5*(statistics.mean(v['pick'][rule]for v in short)+statistics.mean(v['pick'][rule]for v in long))))
for z,v in zip(design,previous,strict=True):
 i=str(z['root']);q=sel[i]
 assert i in byq and z['q']==v['q']==q['prompt'] and z['seq']==v['seq']
 y=z['Y']['answer'];n=z['N']['answer'];point=z['focus']['token']
 assert sum(o['y']==y and o['n']==n for o in byq[i]['H'])==1
 assert point==v['locate']['point'] and (z['prior']=='N')==(n==q['H'])
 orig=next(a for a in hashes[i]['candidates'] if a['answer']==n)
 assert orig['suffix'][point+5]==z['focus']['tid']
 bad=q['values'][n];good=q['values'][y];key=precision.get(i,{}).get(n)
 start=key['exact_index'] if key else bad['start']
 k=bad['width'];total=bad['n']-k+1
 assert bad['n']==z['N']['n'] and good['n']==z['Y']['n']
 beat=(good['excess']<bad['excess']or good['excess']==bad['excess']and z['prior']=='Y')
 ways=sum(j<=point<j+k for j in range(total))
 assert ways/total==v['locate']['uniform']
 t=dict(i=i,s=z['seq'],point=point,token_count=bad['n'],start=start,end=start+k,prior=z['prior'],original_ok=z['prior']=='Y',correct=beat,
  local_hit=start<=point<start+k,old_hit=v['locate']['hit'],hit_and_picked=beat and start<=point<start+k,
  random=ways/total,windows=total,ways=ways,cropped=not q['uncut'],earliest_adjusted=bool(key),old_order=v['ok_select'],length_gap=z['Y']['chars']-z['N']['chars'])
 local.append(t)
assert len(set(v['i']for v in local))==len(local)==43
def count(z):
 c=Counter((x['prior']+'_'+('yes' if x['correct']else 'no')+'_'+('hit' if x['local_hit']else 'miss'))for x in z)
 paths=Counter((str(int(x['old_hit']))+str(int(x['local_hit'])))for x in z)
 return dict(n=len(z),moves=c,vs_old_hit=paths,**{k:sum(t[k]for t in z)for k in ('original_ok','correct','local_hit','old_hit','hit_and_picked','random','earliest_adjusted')})
slices={k:dict(n=len(v['L']),pairs=sum(h[0]for h in v['L']),rates={rule:statistics.mean(z[1]for z in data)for rule,data in v.items()})for k,v in groups.items()}
locations={'all':count(local),'multiple':count([x for x in local if x['windows']>1]),'no_crop_multiple':count([x for x in local if x['windows']>1 and not x['cropped']])}
assert locations['all']['old_hit']==old_check['point_hits']
save('checks/secondary.json',dict(files=used,conditions=slices,local=locations,
 pairs_sha=save('checks/pair-rows.json',byq),focus_sha=save('checks/focus.json',local)))
for k,v in slices.items():
 if k.startswith('both/') or k.endswith('/all'):print(k,v['n'],v['pairs'],{r:round(c,4)for r,c in v['rates'].items()if r in ('excess','more_likely','L','motion')})
print(locations['all'])
