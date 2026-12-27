"""CPU gate only. Receives complete, independently checked rows, never opens training scores."""
from collections import Counter
import math
from statistics import mean
from common import must
DOMAINS=('program','human')
ORDERS=('AB','BA')
def edit(a,b):
    col=list(range(len(a)+1))
    for j,s in enumerate(b):
        prev=col[0];col[0]=j+1
        for i,t in enumerate(a):
            top=col[i+1]
            col[i+1]=min(top+1,col[i]+1,prev+int(t!=s))
            prev=top
    return col[-1]/max(len(a),len(b),1)
def validate(r):
    must(type(r['tokens']) is int and 1<=r['tokens']<=224,'tape length')
    must(r['stop']=='EOS' or (r['stop']=='CAP' and r['tokens']==224),'stop')
    if r['digits'] is None:
        must(r['u'] is None,'invalid score must have no utility')
        return False
    must(len(r['digits'])==len(r['u'])==2 and all(type(x) is int and 0<=x<=5 for x in r['digits']),'invalid digit record')
    must(all(math.isfinite(x) and 0<=x<=5 for x in r['u']),'invalid T3 utility')
    must(isinstance(r['body'],list) and len(r['body'])<r['tokens'] and all(type(x) is int for x in r['body']))
    return True
def decoded(data):
    """A record from the original verified packed.data, after checks on both native rows."""
    ids=data['ids']; pos=data['coords']
    n=len(ids); ends=(151643,151645)
    must(1<=n<=224 and not set(ends).intersection(ids[:-1]))
    must((data['stop']=='EOS' and ids[-1] in ends) or (data['stop']=='CAP' and n==224 and ids[-1] not in ends))
    item=dict(tokens=n,stop=data['stop'],body=None,digits=None,u=None)
    if pos is None:must(data['values'] is None)
    else:
        a,b=pos['at']
        must(0<=pos['body']<a<b<n)
        item.update(body=ids[:pos['body']],digits=[ids[a]-15,ids[b]-15],u=[v['u3'] for v in data['values']])
    validate(item)
    return item
def classify(ab,ba,target):
    must(target in (0,1))
    x,y=ab[0]-ab[1],ba[0]-ba[1]
    delta=(x-y)/2
    same=(x>0 and y<0) or (x<0 and y>0)
    return dict(d_ab=x,d_ba=y,delta=delta,correct=((1-2*target)*delta>0),
                same=same,order_class='same' if same else 'tie' if x==0 or y==0 else 'opposite')
def one_phase(samples,rows):
    keys={k+'/'+o for k in samples for o in ORDERS}
    must(len(samples)==32 and Counter(samples.values())=={'program':16,'human':16})
    must(set(rows)==keys and len(rows)==64,'missing, duplicate or extra orders')
    valid={k:validate(v) for k,v in rows.items()}
    return dict(valid=sum(valid.values()),bad=sorted(k for k in rows if not valid[k]),
        equal_digits=sum(valid[k] and r['digits'][0]==r['digits'][1] for k,r in rows.items()),
        capped=sum(r['stop']=='CAP' for r in rows.values()))
def gates(phase0,phase1,stats):
    must(set(stats)==set(DOMAINS))
    checks={'valid':phase0['valid']==phase1['valid']==64,
            'post_equal_digits':100*phase1['equal_digits']<=15*64}
    for kind,t in stats.items():
        checks[kind+'_length']=t['length_total_delta']<=8*32
        checks[kind+'_loss']=t['loss']<=1
        checks[kind+'_gain']=t['gain']>=t['loss']
        checks[kind+'_same']=t['same_after']-t['same_before']>=-1
    checks['same_all']=sum(t['same_after']-t['same_before'] for t in stats.values())>=2
    return checks
def decision(samples,targets,before,after):
    """Missing technical package raises; natural missing marks => scientific stop. No partial scoring."""
    must(set(targets)==set(samples) and all(type(i) is int and i in (0,1) for i in targets.values()))
    pre=one_phase(samples,before);post=one_phase(samples,after)
    if pre['valid']!=64 or post['valid']!=64:
        return dict(route='STOP_D0_ZERO_FIT',passed=False,before=pre,after=post,reasons=['valid'],stats=None)
    out={};stats={}
    for k in sorted(samples):
        ids=[k+'/'+o for o in ORDERS]
        a,b=[classify(*(d[j]['u'] for j in ids),targets[k]) for d in (before,after)]
        r=dict(kind=samples[k],before=a,after=b,loss=int(a['correct'] and not b['correct']),
          gain=int(b['correct'] and not a['correct']),length_delta=[after[j]['tokens']-before[j]['tokens'] for j in ids],
          report_edits=[edit(before[j]['body'],after[j]['body']) for j in ids])
        out[k]=r
    for kind in DOMAINS:
        cases=[r for r in out.values() if r['kind']==kind];must(len(cases)==16)
        ds=[d for r in cases for d in r['length_delta']]
        ratios=[e for r in cases for e in r['report_edits']]
        s=dict(length_total_delta=sum(ds),mean_length_delta=mean(ds),gain=sum(r['gain'] for r in cases),
            loss=sum(r['loss'] for r in cases),report_gt_half=sum(e>.5 for e in ratios))
        for phase in ('before','after'):
            for name in ('correct','same'):
                s[name+'_'+phase]=sum(r[phase][name] for r in cases)
            s['orders_'+phase]=dict(Counter(r[phase]['order_class'] for r in cases))
            s['debiased_ties_'+phase]=sum(r[phase]['delta']==0 for r in cases)
        s['correct_to_tie']=sum(r['before']['correct'] and r['after']['delta']==0 for r in cases)
        s['tie_to_correct']=sum(r['before']['delta']==0 and r['after']['correct'] for r in cases)
        must(s['correct_after']-s['correct_before']==s['gain']-s['loss'])
        stats[kind]=s
    checks=gates(pre,post,stats)
    ok=all(checks.values())
    return dict(route='ALLOW_ONE_FRESH_FIT' if ok else 'STOP_D0_ZERO_FIT',passed=ok,before=pre,after=post,
             checks=checks,reasons=sorted(k for k,v in checks.items() if not v),stats=stats,pairs=out)

