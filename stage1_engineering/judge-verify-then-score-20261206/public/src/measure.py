"""Score question-paired comparisons and original seven-slot pool extrema."""
from pathlib import Path
from collections import Counter
import sys,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import numpy as np
from scipy.stats import binomtest
def pred(us):
    a,b=us
    return None if a is None or b is None or a==b else int(b>a)
def route(public,long):
    if public>=204 and long>=147:return 'MAINTAINED'
    if public<=190 or long<=130:return 'HARMED'
    return 'INTERMEDIATE'
def summaries(rows,cols):
    if not rows:return {}
    ordered=sorted(rows,key=lambda r:int(r['id'].split('-')[1]))
    live=np.array([int(r['correct']) for r in ordered]);n=len(live)
    rng=random.Random(20261130);samples=np.array([rng.choices(range(n),k=n) for _ in range(10000)],dtype=np.int32)
    result={}
    for c in cols:
        prior=np.array([int(r[c]) for r in ordered]);delta=live-prior
        gain=int((delta==1).sum());loss=int((delta==-1).sum());nd=gain+loss
        result[c]=dict(n=n,correct=int(live.sum()),baseline_correct=int(prior.sum()),gain=gain,loss=loss,net=gain-loss,
                       both=int(((live==1)&(prior==1)).sum()),neither=int(((live==0)&(prior==0)).sum()),
                       p_two=binomtest(gain,nd,.5).pvalue if nd else 1.,p_greater=binomtest(gain,nd,.5,alternative='greater').pvalue if nd else 1.,
                       mean_delta=delta.mean().item(),ci=np.quantile(delta[samples].mean(axis=1),[.025,.975],method='linear').tolist())
    return result
def quant(v):
    if not v:return None
    return dict(mean=float(np.mean(v)),**dict(zip(('min','p10','p25','median','p75','p90','max'),np.quantile(v,[0,.1,.25,.5,.75,.9,1],method='linear').tolist())))
def measures(d):
    vals=list(d);n=len(vals)
    return dict(n=n,valid=sum(v['u'] is not None for v in vals),cap=sum(v['stop']=='CAP' for v in vals),eos=sum(v['stop']=='EOS' for v in vals),
                tokens_total=sum(v['tokens'] for v in vals),tokens=quant([v['tokens'] for v in vals]),Z=quant([v['Z'] for v in vals if v['Z'] is not None]),multi=sum(len(v['hits'])>1 for v in vals))
def pool_group(g,us):
    slots=g['slots'];valid=[i for i,slot in enumerate(slots) if us[i] is not None and slot['nonblank']]
    lo=hi=spread=None;tops=[];lows=[];pair=None
    if valid:
        hi=max(us[j] for j in valid);lo=min(us[j] for j in valid);spread=hi-lo
        tops=[j for j in valid if us[j]==hi];lows=[j for j in valid if us[j]==lo]
        if hi>lo:
            pair=next(([i,j] for i in tops if slots[i]['chars']<=2500 for j in lows if slots[i]['strip_sha']!=slots[j]['strip_sha']),None)
    return dict(id=g['id'],n_valid=len(valid),scores=us,spread=spread,legal=pair is not None,wide=pair is not None and spread>=.10,
                overcap=any(slots[j]['chars']>2500 for j in tops),all_max_overcap=bool(tops) and all(slots[j]['chars']>2500 for j in tops),high_slots=tops,low_slots=lows,pair=pair)
def main():
    pin=package_pin();r=read(P/'readouts.json');quality=read(P/'verification.json');assert quality['readouts']==sha(P/'readouts.json')
    truth=read(P/'truth.json');rows=[];group_table=[];raw_table=[]
    for x in truth['public']:
        us=[r[k]['u'] for k in x['keys']];v=pred(us)
        assert (pred(x['raw'])==x['winner'])==x['raw_ok'] and (pred(x['cal'])==x['winner'])==x['cal_ok']
        rows.append(dict(**x,probe=us,pred=v,correct=v==x['winner'],strict=v is not None,missing=None in us,tie=None not in us and us[0]==us[1]))
    by=dict(all=rows,short=[x for x in rows if x['short']],near=[x for x in rows if x['near']],long=[x for x in rows if not x['short']],strictly_longer=[x for x in rows if x['delta']>0],equal=[x for x in rows if x['delta']==0])
    summaries_pub={}
    for k,rr in by.items():
        summaries_pub[k]=dict(n=len(rr),correct=sum(x['correct'] for x in rr),strict=sum(x['strict'] for x in rr),missing=sum(x['missing'] for x in rr),ties=sum(x['tie'] for x in rr),paired=summaries(rr,['raw_ok','cal_ok']))
    b={g['id']:g for g in truth['raw_pool_baseline']}
    for g in truth['pool']:
        cached=pool_group(g,[x['raw'] for x in g['slots']]);ref=b[g['id']]
        assert (cached['legal'],cached['wide'],cached['overcap'],cached['pair'])==(ref['legal'],ref['spread_group'],ref['any_overcap_at_max'],ref['pair'])
        measured=pool_group(g,[r[x['key']]['u'] for x in g['slots']])
        group_table.append(measured);raw_table.append(cached)
    def pool_tot(table):
        return {k:sum(x[k] for x in table) for k in ('legal','wide','overcap','all_max_overcap')}
    src=summaries_pub['all'];lng=summaries_pub['long']
    write(P/'per-question.json',rows);write(P/'per-pool.json',dict(probe=group_table,raw=raw_table))
    ledger=read(P/'resource-ledger.json')
    summary=dict(protocol=pin,readout='first Score marker incl inline',route=route(src['correct'],lng['correct']),public=summaries_pub,
                 pool={'probe':pool_tot(group_table),'raw':pool_tot(raw_table),'groups':16},health={g:measures(v for v in r.values() if v['group']==g) for g in ('public','pool')},
                 mechanical=dict(reused=True,correct=4,n=4,source='provenance/SUPPLEMENT_RESULT.md',new_directions=0),verify_sha=sha(P/'verification.json'),gpu_seconds=ledger['total_seconds'],gradient_updates=0,external_api_calls=0)
    write(P/'summary.json',summary)
if __name__=='__main__':main()
