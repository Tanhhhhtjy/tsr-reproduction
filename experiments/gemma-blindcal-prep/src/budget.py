import statistics,collections,math
def rollup(a):
 t=sum(r['seconds']for r in a);size=sum(r['n_out']for r in a);cap=a[0]['cap']
 return dict(n=len(a),s=t,valid=sum(x['valid']for x in a),terminated=sum(x['ended']for x in a),out_tokens=size,mean_out=size/len(a),
  mean_s=t/len(a),tokens_s=size/t,natural_s=t/len(a),cap_s=statistics.mean(z['seconds']*cap/z['n_out']for z in a),
  min_input=min(z['n_in']for z in a),max_input=max(z['n_in']for z in a),
  peak_reserved=max(z['reserve']for z in a),min_spare=min(z['spare']for z in a))
def lookup(a,x):
 return next(y for y in a if y>=x)
def speeds(reconstruction,prof):
 out={}
 for kind in ['zero','base']:
  out[kind]={}
  for k,turn in [('Q',1),('B',2)]:
   bins=prof['prompt_bins'][k]; readings=[]
   for card in reconstruction['cards']:
    subset=[q for q in card['speeds']if q['turn']==turn and q['variant']==kind]
    assert len(subset)==20*turn
    readings.append(dict(total=rollup(subset),bins={str(v):rollup([a for a in subset if lookup(bins,a['n_in'])==v])for v in bins}))
   out[kind][k]=dict(cards=readings)
   for mode in ('natural_s','cap_s'):
    out[kind][k][mode]={str(v):max(r['bins'][str(v)][mode]for r in readings)for v in bins}
 return out
def interval(a,k):
 # Upper quantile endpoint per equal-probability bucket. Does not use blind records.
 assert len(a)>=k
 return [sorted(a)[math.ceil(i*len(a)/k)-1]for i in range(1,k+1)]
def partition(phase,groups,prof):
 switch=prof['switch'];work=prof['duration']-prof['load']-prof['seal']-prof['return_min']
 assert work==1600
 leases=[];blocks=[];used=0.
 def flush():
  nonlocal used,blocks
  if not blocks:return
  sec=used+prof['load']+prof['seal']
  leases.append(dict(phase=phase,steps=blocks,wall_s=sec,work_and_switch_s=used,reserve_s=prof['duration']-sec,gpu_hours=sec/1800))
  used=0.;blocks=[]
 for key,actions in groups:
  count=0
  for n,cost in actions:
   assert n in (1,2)and cost>0 and cost<=work
   extra=switch if blocks and blocks[-1]['key']!=key else 0
   if used+extra+cost>work:
    flush();extra=0
   if not blocks or blocks[-1]['key']!=key:blocks.append(dict(key=key,start=count+1,stop=count,job_s=0.))
   steps=blocks[-1]
   steps['job_s']+=cost;count+=n;steps['stop']=count
   used+=extra+cost
 flush()
 assert all(x['reserve_s']>=350-1e-6 for x in leases)
 return leases
def snapshot(c,key):
 return max(q['training']['speeds'][key]['mean_seconds']for q in c['cards'])
def plan(data,m,prof,c,variant):
 jobs={};j=m['HS2_prompt_only'];p=m['P_total_only']
 assert len(j)==1024 and len(p)==512 and m['assay']==0
 assert all(len(b)==2 and b[0]==b[1]for q,b in j)
 assert max(a for a,b in p)<=256 and max(z for a,b in p for z in b)<=512
 qlens=[z[0]for z in j];blens=[z[1][0]for z in j]
 def stream(key,lengths,mode,turn):
  widths=prof['prompt_bins'][turn]
  speed=data[mode][turn][variant]
  scale=2 if turn=='B'else 1
  # B keeps AB and BA on different lanes in the same wave. Q processes two separate singleton requests.
  wanted=sorted([(speed[str(lookup(widths,n))],n)for n in lengths],reverse=True)
  if turn=='B':
   waves=[(2,1.20*t)for t,_ in wanted]
  else:
   assert not len(wanted)%2
   waves=[(2,1.20*max(wanted[x][0],wanted[x+1][0]))for x in range(0,len(wanted),2)]
  bins={str(z):scale*sum(lookup(widths,x)==z for x in lengths) for z in widths}
  rows=sum(n for n,t in waves);assert rows==sum(bins.values())==len(wanted)*scale
  jobs[key]=dict(count=rows,mode=mode,unit='directions'if scale==2 else 'single prompts',bucket_rows=bins,wall_s=sum(t for _,t in waves),n_waves=len(waves))
  return key,waves
 def train():
  keys=['prog1','prog2','bt_p50','bt_p99','bt_maximum']
  slow={k:snapshot(c,k)for k in keys}
  buckets=dict(prog1=256,prog2=512,bt_p50=1536,bt_p99=3008,bt_maximum=5760)
  bt=[next(tag for tag in keys[2:]if n+224<=buckets[tag])for n in blens]
  rates=sorted([slow[k]for k in bt],reverse=True)
  p95=c['collective']['end_to_end']['p95']
  # Sort only an anonymous multiset of costs. This is not the future optimization order.
  work=[(1,1.3*(sum(rates[t:t+4])+2*(slow['prog1']+slow['prog2'])+p95))for t in range(0,len(rates),8)]
  assert len(work)==128
  # Upper envelope under arbitrary 8-pair groupings, assuming balanced rank assignment.
  # First 512 most expensive serves give an upper bound on the sum of the slowest four of each eight.
  upper=1.30*(sum(rates[:512])+128*(2*(slow['prog1']+slow['prog2'])+p95))
  jobs['train']=dict(count=len(work),unit='synchronized steps',median_s=statistics.median(t for _,t in work),max_s=max(t for _,t in work),wall_s=sum(t for _,t in work),
   upper_permutation_s=upper,measured_warm_s=slow,bt_bucket_pairs=dict(collections.Counter(bt)),measured_reduce_s=p95,blocked_proxy='8 human (4 per rank), 4 program (2 per rank), T1 then two T2, 1 x FP32 per-step full-vector average',
   upper_token_charges=dict(HS2_BT=2*sum(n+224 for n in blens),PROG=sum(x+sum(y)for x,y in p)))
  return 'train',work
 first=[stream('fit_ref',qlens,'base','Q'),stream('fit_cmp',blens,'base','B')]
 fit=[train()]
 control=[]
 for a in ('known','holdout','fresh'):
  control.extend([stream(a+'_ref',[368]*24,'zero','Q'),stream(a+'_cmp',[2032]*24,'zero','B')])
 test=[stream('assay_ref',interval(qlens,256),'zero','Q'),stream('assay_cmp',interval(blens,256),'zero','B')]
 # Cold boundaries separate preparation, training and blind evaluation. Each control package is sealed before starting its successor.
 leases=[]
 for phase,tasks in (('cache',first),('train',fit),('controls_then_assay',control+test)):
  leases.extend(partition(phase,tasks,prof))
 for idx,x in enumerate(leases,1):x['segment']=idx
 assert sum(v['count']for k,v in jobs.items()if k!='train')==3072+216+768
 for k,job in jobs.items():
  sub=[p for z in leases for p in z['steps'] if p['key']==k]
  ids=[j for r in sub for j in range(r['start'],r['stop']+1)]
  assert ids==list(range(1,job['count']+1))
  assert math.isclose(sum(r['job_s'] for r in sub),job['wall_s'])
  if k!='train':assert all(r['start']%2==1 and r['stop']%2==0 for r in sub)
 secs=sum(x['wall_s']for x in leases)
 return dict(jobs=jobs,active_wall_s=secs,planned_gpu_h=secs/1800,segments=len(leases),max_reserved_gpu_h=len(leases)*2100/1800,lease_rows=leases,
  by_phase={q:dict(segments=len(t),wall_s=sum(z['wall_s'] for z in t))for q in ['cache','train','controls_then_assay']if(t:=[x for x in leases if x['phase']==q])})
