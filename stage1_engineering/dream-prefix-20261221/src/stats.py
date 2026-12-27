"""Pair changes, unconditional invalid cases and historical request counts."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from collections import Counter
rows=read('rows')
digits=read('candidates')
prev=ref()
proof=read('independent')
replay=read('replay')
test=read('fixtures')
t=read('token-counts')
hist=read('tokens')
assert proof['status']=='MATCH' and len(rows)==5000 and test['verdict']=='PASS'
def detail(a,b):
    if a==b:return 'both_dropped_same' if 'reason' in a else 'identical'
    if 'reason' in a:return 'drop_reason_only' if 'reason' in b else 'missing'
    if 'reason' in b:return 'extra'
    return {(1,0):'chosen',(0,1):'rejected',(1,1):'both',(0,0):'metadata_only'}[(a['H']!=b['H'],a['R']!=b['R'])]
def compare(out,target):
    bundle=Counter()
    counts=Counter()
    cause=Counter()
    for a,b in zip(out,target,strict=True):
        d=detail(a,b)
        counts[d]+=1
        if a!=b:
            key=(a.get('reason','kept'),b.get('reason','kept'))
            cause[' -> '.join(key)]+=1
        if d in ('chosen','rejected','both','metadata_only'):
            bundle['change_positive_source']+=int(a['pos']!=b['pos'])
            bundle['change_negative_source']+=int(a['s']!=b['s'])
            bundle['strictly_improved_high']+=int(a['hi']<b['hi'])
            bundle['strictly_lower_low']+=int(a['lo']>b['lo'])
            bundle['unchanged_extremes']+=int(a['lo']==b['lo'] and a['hi']==b['hi'])
    kept=sum('H' in a for a in out)
    equal=counts['identical']+counts['both_dropped_same']
    n=len(out)
    changed=sum(counts[k] for k in ('chosen','rejected','both'))
    assert n==sum(counts.values())
    assert sum('H' in b for b in target)==kept+counts['missing']-counts['extra']
    return dict(retained=kept,exact=equal,different=n-equal,changed_both_retained=changed,
                text_or_membership=changed+counts['missing']+counts['extra'],counts=dict(counts),
                among_changed_retained=dict(bundle),transition=dict(cause))
curves={}
seq={}
for k in ('P','F'):
    sets=[[u['states'][u[k][j]] for u in rows] for j in range(8)]
    seq[k]=sets
    stable=[max((j+1 for j,id_ in enumerate(r[k]) if id_!=r[k][-1]),default=0) for r in rows]
    pts=[]
    for j in range(8):
        point=compare(sets[j],sets[-1])
        point.update(k=j,stable_suffix=sum(v<=j for v in stable),first_stable=sum(v==j for v in stable))
        point['certified_by_k']=sum((g['P'] if k=='P' else len(g['F']))<=j for g in (x['paths']['serial'] for x in rows))
        assert point['certified_by_k']<=point['stable_suffix']<=point['exact']
        pts.append(point)
    curves[k]=pts
neg={label:compare([r['states'][r['wrong'][i]] for r in rows],seq['F'][-1]) for i,label in enumerate(replay['negative_controls'])}
for j,v in enumerate(neg.values()):assert v['different']==proof['negative_disagreements'][str(j)]
roles={l:{k:sum(b[k] for b in a) for k in ('requests','input_tokens','output_tokens')} for l,a in hist['metrics'].items()}
assert all(v['requests']==35000 for v in roles.values())
counts={k:sum(map(sum,b)) for k,b in t.items()}
check_cost={k:dict(encoded_text=v,recorded=roles[k]['output_tokens'],difference=v-roles[k]['output_tokens']) for k,v in counts.items()}
cost={}
for mode in ['serial','waves','eligible']:
    m=[r['paths'][mode] for r in rows]
    rec={}
    for k in 'PF':
        q=[list(range(g['P'])) if k=='P' else g['F'] for g in m]
        call=sum(map(len,q))
        assert call==proof['calls'][mode+'_'+k]
        each={};n0=sum(not b for b in q)
        for typ in [k+'judge']+(['Fanswer'] if k=='F' and mode!='eligible' else []):
            inc=sum(sum(t[typ][i][j] for j in a) for i,a in enumerate(q))
            each[typ]=dict(read=inc,not_read=counts[typ]-inc,no_query_rows=sum(sum(t[typ][i]) for i,a in enumerate(q) if not a),share_not_read=1-inc/counts[typ])
        rec[k]=dict(lookups=call,omitted=35000-call,omitted_rate=(35000-call)/35000,whole_rows=n0,
                    calls_omitted_whole_rows=n0*7,calls_omitted_partial=35000-call-7*n0,
                    calls_histogram=dict(Counter(map(len,q))),reason=dict(Counter(g['past' if k=='P' else 'future'] for g in m)),proxy=each)
    total=sum(z['omitted'] for z in rec.values())
    rec['all']=dict(calls_made=105000-total,omitted=total,omitted_rate=total/105000,C_calls=35000,omitted_judge_reencoded=sum(rec[s]['proxy'][s+'judge']['not_read'] for s in 'PF'))
    cost[mode]=rec
# Fixed P and F prefix endpoint shifts, by type of source.
ledger=Counter()
for r,o,x in zip(rows,prev,digits,strict=True):
    b=r['paths']['serial']
    if not b['F']:
        assert not ('H' in o['D1'] or 'H' in o['D2'])
        ledger['skip_all_F']+=1
    if r['F'][6]!=r['F'][7]:ledger['F_last_'+o['route']]+=1
    if r['F'][1]!=r['F'][7]:ledger['F_after_one_'+o['route']]+=1
    if r['F'][0]!=r['F'][7]:ledger['F_after_zero_'+o['route']]+=1
    if 'H' in o['D2']:
        ledger['selected_'+o['route']]+=1
        if o['D2']['pos']=='Mf':
            pos=next(j+1 for j,(s,k,_,n) in enumerate(x['F']) if k==o['D2']['H'] and s==o['D2']['hi'])
            ledger['from_F_slot_'+str(pos)]+=1
        if o['D2']['s']=='M0':
            pos=next(j+1 for j,(s,k,_,n) in enumerate(x['P']) if k==o['D2']['R'] and s==o['D2']['lo'])
            ledger['from_P_slot_'+str(pos)]+=1
    if r['wrong'][0]!=r['F'][-1]:
        first=next(a for a in x['F'] if a[0]==5)
        ledger['first5_'+('overcap' if first[3]>2500 else 'identical')]+=1
    eligible=r['paths']['eligible']
    if eligible['future']=='future_backfill':
        ledger['backfill_'+o['route']]+=1
    if b['future']=='valid_five' and len(b['F'])==1:ledger['stable_after_one_five']+=1
    assert len(eligible['F'])<=len(b['F'])<=len(r['paths']['waves']['F'])
    assert r['paths']['serial']['P']==eligible['P']<=r['paths']['waves']['P']
out=dict(id=R.name,chain='tsr-stage1-a800-rebuild-20261119T095410Z',unit='fixed training row, exact old scores',n=5000,run='iter1',
         final='EXACT_TABLE_REPLAY_ONLY',evidence_labels='No new quality measurement, no online throughput estimate',
         train_sha=replay['train_sha'],invalid_score_rows_by_source=replay['invalid'],curves=curves,
         naive=neg,lookup=cost,properties=dict(ledger),historical=roles,token_check=check_cost,resource=dict(new_gpu_seconds=0,new_answers=0,new_judgments=0,new_training=0,external_api=0))
save('summary',out)
print(json.dumps(dict(verdict=out['final'],cost={k:v['all'] for k,v in cost.items()},naive={k:v['different'] for k,v in neg.items()},properties=out['properties']),sort_keys=True))
