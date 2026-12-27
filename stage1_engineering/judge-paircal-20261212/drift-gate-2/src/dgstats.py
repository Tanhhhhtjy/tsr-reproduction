"""Revised CPU reducer. Inputs must already be integrity-checked natural-generation records."""
import sys,math
from collections import Counter
from common import P,must
sys.path.insert(0,str(P/'src'))
from qualitative import veto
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
        must(r['u'] is r['Z'] is None,'invalid score must have no utility')
        return False
    must(len(r['digits'])==len(r['u'])==len(r['Z'])==2 and all(type(x) is int and 0<=x<=5 for x in r['digits']),'invalid digit record')
    must(all(math.isfinite(x) and 0<=x<=5 for x in r['u']),'invalid T3 utility')
    must(all(math.isfinite(x) and 0<=x<=1+1e-12 for x in r['Z']),'invalid probability mass')
    must(isinstance(r['text'],str) and isinstance(r['body'],list) and len(r['body'])<r['tokens'] and all(type(x) is int for x in r['body']))
    return True
def decoded(data,decode=None):
    ids=data['ids']; pos=data['coords']
    n=len(ids); ends=(151643,151645)
    must(1<=n<=224 and not set(ends).intersection(ids[:-1]))
    must((data['stop']=='EOS' and ids[-1] in ends) or (data['stop']=='CAP' and n==224 and ids[-1] not in ends))
    item=dict(tokens=n,stop=data['stop'],body=None,text=None,digits=None,u=None,Z=None)
    if pos is None:must(data['values'] is None)
    else:
        a,b=pos['at']
        must(0<=pos['body']<a<b<n)
        text=ids[:pos['body']]
        item.update(body=text,text=decode(text),digits=[ids[a]-15,ids[b]-15],
                    u=[v['u3'] for v in data['values']],Z=[v['Z'] for v in data['values']])
    validate(item)
    return item
def classify(ab,ba,target):
    must(target in (0,1))
    x,y=ab[0]-ab[1],ba[0]-ba[1]
    delta=(x-y)/2
    same=(x>0 and y<0) or (x<0 and y>0)
    ok=(1-2*target)*delta>0
    return dict(d_ab=x,d_ba=y,delta=delta,correct=ok,same=same,both_correct=same and ok,both_wrong=same and not ok,
                order_class='same' if same else 'tie' if x==0 or y==0 else 'opposite')
def compatibility(row_a,row_b,winner,truth):
    # Exact src/runtime.py eligibility: two discrete comparisons, T3 and original veto in remapped slots.
    signs=[];values=[]
    for j,row in enumerate([row_a,row_b]):
        w=winner^j
        signs.extend([ORDERS[j]+'/'+err for err in veto(row['text'],w,truth['gold'],truth['foil'])])
        if row['digits'][w]<row['digits'][1-w]:values.append(ORDERS[j]+'/inverted_digit')
    if not classify(row_a['u'],row_b['u'],winner)['correct']:values.append('nonpositive_signed_delta')
    return dict(compatible=not (signs or values),text_pass=not signs,vetoes=signs+values)
def one_phase(samples,rows,n=32):
    keys={k+'/'+o for k in samples for o in ORDERS}
    must(Counter(samples.values())=={'program':n,'human':n})
    must(set(rows)==keys and len(rows)==4*n,'incomplete technical package')
    valid={k:validate(v) for k,v in rows.items()}
    equal={};length={}
    for kind in DOMAINS:
        keep=[k for k in keys if samples[k.rsplit('/',1)[0]]==kind]
        length[kind]=sum(rows[k]['tokens'] for k in keep)
        equal[kind]=sum(valid[k] and rows[k]['digits'][0]==rows[k]['digits'][1] for k in keep)
    empty=sorted(k for k,v in rows.items() if valid[k] and (not v['body'] or not v['text'].strip()))
    zs=[z for k,r in rows.items() if valid[k] for z in r['Z']]
    return dict(valid=sum(valid.values()),bad=sorted(k for k in rows if not valid[k]),empty=empty,
        equal_digits=equal,length=length,Z_count=len(zs),Z_min=min(zs,default=None),Z_below=sum(x<.90 for x in zs),
        capped=sum(r['stop']=='CAP' for r in rows.values()))
def health(a,n=32):
    return a['valid']==4*n and not a['empty'] and a['Z_count']==8*n and a['Z_below']==0
def reduce_live(samples,targets,truth,before,after,stage):
    n=32
    must(stage in ("preflight","endpoint"))
    must(n in (16,32))
    must(set(truth)=={k for k in samples if samples[k]=='program'})
    must(set(targets)==set(samples) and all(type(i) is int and i in (0,1) for i in targets.values()))
    pre=one_phase(samples,before,n);post=one_phase(samples,after,n)
    if pre['valid']!=4*n or post['valid']!=4*n:
        return dict(route='STOP_D0_ZERO_FIT' if stage=='preflight' else 'MODEL_INSTRUMENT_FAIL',passed=False,before=pre,after=post,reasons=['valid'],stats=None)
    out={};stats={}
    for k in sorted(samples):
        ids=[k+'/'+o for o in ORDERS]
        slots=[]
        for d in (before,after):
            v=classify(*(d[j]['u'] for j in ids),targets[k])
            if samples[k]=='program':v.update(compatibility(*(d[j] for j in ids),targets[k],truth[k]))
            slots.append(v)
        a,b=slots
        r=dict(kind=samples[k],before=a,after=b,loss=int(a['correct'] and not b['correct']),
          gain=int(b['correct'] and not a['correct']),length_delta=[after[j]['tokens']-before[j]['tokens'] for j in ids],
          report_edits=[edit(before[j]['body'],after[j]['body']) for j in ids])
        out[k]=r
    for kind in DOMAINS:
        cases=[r for r in out.values() if r['kind']==kind];must(len(cases)==n)
        ds=[d for r in cases for d in r['length_delta']]
        ratios=[e for r in cases for e in r['report_edits']]
        s=dict(length_total_delta=sum(ds),mean_length_delta=sum(ds)/(2*n),gain=sum(r['gain'] for r in cases),
            loss=sum(r['loss'] for r in cases),report_gt_half=sum(e>.5 for e in ratios))
        names=['correct','same','both_correct','both_wrong']+(['compatible','text_pass'] if kind=='program' else [])
        for phase in ('before','after'):
            for name in names:s[name+'_'+phase]=sum(r[phase][name] for r in cases)
            s['orders_'+phase]=dict(Counter(r[phase]['order_class'] for r in cases))
            s['debiased_ties_'+phase]=sum(r[phase]['delta']==0 for r in cases)
        for name in names:s[name+'_delta']=s[name+'_after']-s[name+'_before']
        s['correct_to_tie']=sum(r['before']['correct'] and r['after']['delta']==0 for r in cases)
        s['tie_to_correct']=sum(r['before']['delta']==0 and r['after']['correct'] for r in cases)
        must(s['correct_delta']==s['gain']-s['loss'])
        must(s['same_delta']==s['both_correct_delta']+s['both_wrong_delta'])
        stats[kind]=s
    checks=check_conditions(stage,pre,post,stats)
    ok=all(checks.values())
    route=(('ALLOW_ONE_FRESH_FIT' if ok else 'STOP_D0_ZERO_FIT') if stage=='preflight' else
           ('MONITOR_PASS' if ok else 'STOP_SCIENTIFIC'))
    return dict(stage=stage,route=route,passed=ok,before=pre,after=post,checks=checks,
                reasons=sorted(k for k,v in checks.items() if not v),stats=stats,pairs=out,
                pooled=pooled(stats))
def pooled(stats):
    must(set(stats)==set(DOMAINS))
    return {k:sum(z[k] for z in stats.values()) for k in
        ['gain','loss']+[m+'_'+j for m in ('same','correct','both_correct','both_wrong') for j in ('before','after','delta')]}
def check_conditions(stage,pre,post,stats):
    must(stage in ('preflight','endpoint'))
    if stage=='preflight':
        c={'valid':pre['valid']==post['valid']==128,
           'nonempty':not(pre['empty'] or post['empty']),
           'Z':pre['Z_count']==post['Z_count']==256 and pre['Z_below']==post['Z_below']==0}
        for dom in DOMAINS:
            c[dom+'_equal_digits']=100*post['equal_digits'][dom]<=15*64
            c[dom+'_length']=-1280<=stats[dom]['length_total_delta']<=512
        return c
    agg=pooled(stats)
    return {'pooled_losses':agg['loss']<=4,'pooled_non_decrease':agg['gain']>=agg['loss'],
            'strict_same':agg['same_delta']>=3,'both_correct':agg['both_correct_delta']>=0,
            'both_wrong':agg['both_wrong_delta']<=2,'compatible':stats['program']['compatible_delta']>=-3}
def overall(panel,monitor,diagnostic):
    if not diagnostic or panel=='INCOMPLETE' or monitor=='INCOMPLETE':return 'INCOMPLETE'
    if 'MODEL_INSTRUMENT_FAIL' in (panel,monitor):return 'MODEL_INSTRUMENT_FAIL'
    review='REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'
    must(panel in ('STOP_SCIENTIFIC',review) and monitor in ('STOP_SCIENTIFIC','MONITOR_PASS'))
    return review if panel==review and monitor=='MONITOR_PASS' else 'STOP_SCIENTIFIC'
