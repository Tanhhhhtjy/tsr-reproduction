"""Rule for this diagnostic. The control and worker do not read candidate preferences."""
from orig import *
PY=B/'env/bin/python'
def receipt(a):return R/'raw'/(a+'.json')
def progress(stage,**kw):
 d=dict(utc=utc(),stage=stage,training=0,api=0,**kw)
 write(R/'progress.json',d,False)
 with (R/'logs/progress.jsonl').open('a') as f:print(canon(d),file=f)
def protocol():
 lock=local('freeze.json');assert hfile(R/'protocol.json')==lock['sha256']
 doc=local('protocol.json')
 assert doc['state']=='FROZEN'
 for path,v in doc['pins'].items():assert hfile(P/path)==v,path
 for name,(size,tm) in local('checks/assets.json')['files'].items():
  st=(M/name).stat();assert (size,tm)==(st.st_size,st.st_mtime_ns)
 return doc
def witness(rows,labels):
 labels={x['id']:x for x in labels}
 assert len(rows)==len(labels)==32
 groups=defaultdict(dict)
 for j in rows:
  t=labels[j['id']]
  assert t['side'] not in groups[t['case']]
  groups[t['case']][t['side']]=j
 order=[]
 for k in sorted(groups):
  c=groups[k];a=c['ok'];b=c['bad']
  dp=a['expected']-b['expected']
  order.append(dict(case=k,category=k.split('/')[0],good=a['id'],bad=b['id'],diff=dp,win=int(dp>0)-int(dp<0)))
 assert len(order)==16
 wins=Counter(t['category'] for t in order if t['win']==1)
 zz=[j['Z'] for j in rows]
 numerical=min(zz)>=.5 and sum(zz)/len(zz)>=.90
 good=numerical and wins['fact']>0 and sum(wins.values())>wins['fact']
 return dict(n=len(zz),min_Z=min(zz),mean_Z=sum(zz)/len(zz),z_healthy=numerical,strict_wins=dict(wins),order=order,success=good,route='GO' if good else ('STOP_CONTROL_CONTENT' if numerical else 'STOP_CONTROL_FORMAT'))
def health(rows):
 n=len(rows);assert n
 low=sum(t['Z']<.5 for t in rows)
 mean=sum(t['Z'] for t in rows)/n
 return dict(n=n,z_min=min(t['Z'] for t in rows),z_average=mean,n_below_half=low,passed=20*low<=n and mean>=.90)

