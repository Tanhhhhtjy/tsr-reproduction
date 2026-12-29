"""CPU resource envelope only. No live panel files, weights, or external processes."""
import json, math, datetime, statistics
from pathlib import Path
from collections import defaultdict
def load(p):return json.loads(p.read_bytes())
R=Path(__file__).resolve().parent
V=R.parent;D2=V.parents[1]/'d2'
def telemetry(root,step):
    by=defaultdict(list)
    for path in sorted((root/'raw'/step).glob('*/receipt.json')):
        row=load(path)
        caps={x['cap'] for x in row['rows'].values()};assert len(caps)==1
        longest=max(len(x['ids'])for x in row['rows'].values())
        by[caps.pop()].append((len(row['rows']),longest,row['seconds']))
    return {str(k):dict(calls=sum(r[0] for r in z),batches=len(z),gpu_s=math.fsum(t[2]for t in z),
        padded_steps=sum(t[1]for t in z),average_longest=statistics.mean(t[1]for t in z),
        sec_per_batch=statistics.mean(t[2]for t in z),
        sec_per_step=math.fsum(t[2]for t in z)/sum(t[1] for t in z))for k,z in by.items()}
def main():
    old={k:telemetry(V/'run',k)for k in ['blind','extract','pair']}
    d2={k:telemetry(D2,k) for k in ['postq','postc','postb']}
    bank=load(R/'endpoint-ready.json')
    assert bank['q_count']==739 and bank['q_batches']==29 and bank['b_count']==2680
    timing=[json.loads(x)for x in (V/'run/segments/02/logs/events.jsonl').read_bytes().splitlines()]
    times={(k['stage'],k['event']):datetime.datetime.fromisoformat(k['utc'])for k in timing if k.get('stage') and k.get('utc')}
    cpu=math.fsum((times[k,'barrier_ok']-times[k,'end_shards']).total_seconds()for k in old)
    activate=load(V/'run/segments/02/devices/granted.json')['wall']
    load_s=times['blind','start_stage'].timestamp()-activate
    # Sensitivity only: 832 hypothetical B_obj directions if 384 closed views and 32 program monitors route to Reference.
    cases={}
    for name,n0,n1,n2,pad in (('compact',32,24,16,1.),('intermediate',28,22,12,1.),('long',24,20,10,1.15)):
        # approximate 832 C requests. The real count may shift with the first-pass routing and deduplication.
        bs={'Q':29,'C':math.ceil(832/n0),'B_obj':math.ceil(832/n1),'B_open':math.ceil((2680-832)/n2)}
        rate={'Q':d2['postq']['256']['sec_per_step']*old['blind']['256']['average_longest'],
              'C':d2['postc']['64']['sec_per_step']*old['extract']['64']['average_longest'],
              'B_obj':d2['postb']['128']['sec_per_batch'],
              'B_open':d2['postb']['224']['sec_per_step']*old['pair']['224']['average_longest']}
        s={k:math.ceil(n/2)*p*pad for k,n in bs.items() for p in [rate[k]]}
        wall=sum(s.values())+cpu+load_s+10
        cases[name]=dict(batches=bs,effective_batch=[n0,n1,n2],seconds=s,decode_multiplier=pad,estimated_s=wall,
                         estimated_min=wall/60,under_2015s=wall<=2015)
    print(json.dumps(dict(preliminary=True,no_inference=True,authority=False,loaded_labels=False,
        assumptions='Use the 29 sealed first-pass batches. Assume 832 independent C calls, 832 objective comparisons and 1848 open directions. Vary mean effective batch sizes. Fit training mean decode lengths except D2 for B_obj. All decode rates use D2 post-training batch seconds per padded step, not a guarantee. Add 10 s release slack.',
        opening_s=load_s,barriers_s=cpu,prior_fit_training=old,training_side_d2=d2,scenarios=cases,
        allocation_hard_limit_s=2100,last_new_batch_by_s=2015,approval_needed=True),indent=2,sort_keys=True))
if __name__=='__main__':main()
