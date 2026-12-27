from pathlib import Path
from collections import Counter,defaultdict
from statistics import median,mean
import sys,math,csv
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import numpy as np
def archive(stage):
    f=RUN/f'checks/{stage}-values.json'
    assert sha(f)==read(RUN/f'checks/{stage}-seal.json')['values']
    return read(f)
def make_views(split,scores,source_ids=None):
    sources={s['source']:s for s in read(S/f'private/{split}-truth.json')}
    lengths={i['key']:i['length'] for i in read(RUN/f'packages/{split}/index.json')}
    output=[]
    for p in read(S/f'private/{split}-pairs.json'):
        sid=p['source']
        if source_ids is not None and sid not in source_ids:continue
        s=sources[sid];v=s['rows'][p['variant']];other=s['rows'][1-p['variant']]
        w=v['slot'];assert w==p['winner_slot'] and w!=other['slot'] and v['slots']==other['slots'] and v['id']==p['id']
        u=[scores[k]['u'] for k in p['keys']];digits=[scores[k]['digit'] for k in p['keys']]
        pred=None if None in u or u[0]==u[1] else int(u[1]>u[0])
        d=None if None in u else u[w]-u[1-w]
        menu=s['menu'];correct_menu=(menu.index(v['value']) if menu else None)
        delta=None;high_slot=None
        if p['label_type']=='numeric':
            delta=abs(int(v['value'])-int(other['value']));assert delta>0
            high_slot=w if int(v['value'])>int(other['value']) else 1-w
        char=[len(t) for t in v['slots']];nt=[lengths[k] for k in p['keys']]
        def bigger(a):return None if a[0]==a[1] else int(a[1]>a[0])
        selected_value=None if pred is None else (v['value'] if pred==w else other['value'])
        a=dict(source=sid,view=p['id'],variant=p['variant'],style=p['style'],family=p['family'],typ=p['label_type'],winner=w,pred=pred,correct=pred==w,valid=None not in u,margin=d,abs_margin=None if d is None else abs(d),digits=digits,utility=u,true_digit=digits[w],false_digit=digits[1-w],true_u=u[w],false_u=u[1-w],delta=delta,high_slot=high_slot,correct_menu=correct_menu,menu_pick=None if not menu or selected_value is None else menu.index(selected_value),char_larger=bigger(char),token_larger=bigger(nt),char_diff=char[w]-char[1-w],token_diff=nt[w]-nt[1-w],selected_value=selected_value,true_value=v['value'])
        output.append(a)
    return sorted(output,key=lambda r:(r['source'],r['variant']))
def flagdict(vs):
    out=defaultdict(list)
    for r in vs:out[r['source']].append(r)
    assert all(len(ls)==2 for ls in out.values())
    return {s:sum(v['correct'] for v in ls) for s,ls in out.items()}
def summarize(rows):
    src=flagdict(rows);sizes=Counter(src.values())
    return dict(sources=len(src),both=sizes[2],one=sizes[1],neither=sizes[0],views=len(rows),correct=sum(r['correct'] for r in rows),tie_or_missing=sum(r['pred'] is None for r in rows))
def compare(a,b):
    # Returns a-b at the source level; view-level bootstrap also clusters variants.
    aa=flagdict(a);bb=flagdict(b);assert aa.keys()==bb.keys()
    strata=defaultdict(set)
    for r in a:strata[r['family'],r['style']].add(r['source'])
    differences=np.zeros((4000,2));rng=np.random.default_rng(20261206)
    for cell in sorted(strata):
        keys=sorted(strata[cell]);v=np.array([[int(aa[k]==2)-int(bb[k]==2),(aa[k]-bb[k])/2] for k in keys]);differences+=v[rng.integers(0,len(v),(4000,len(v)))].sum(1)
    conf=np.quantile(differences/len(aa),[.025,.975],axis=0).T.tolist()
    g=sum(aa[k]==2 and bb[k]!=2 for k in aa);l=sum(aa[k]!=2 and bb[k]==2 for k in aa)
    n=g+l;p=min(1.,2*sum(math.comb(n,i) for i in range(min(g,l)+1))/2**n)
    return dict(gained=g,lost=l,net=g-l,source_difference=(g-l)/len(aa),source_CI=conf[0],view_difference=(sum(aa.values())-sum(bb.values()))/(2*len(aa)),view_CI=conf[1],paired_two_sided_p=p)
def viewstat(rs):
    ms=[r['margin'] for r in rs if r['margin'] is not None]
    return dict(n=len(rs),correct=sum(r['correct'] for r in rs),strict=sum(r['pred'] is not None for r in rs),median_signed=median(ms) if ms else None,median_abs=median([abs(x) for x in ms]) if ms else None)
def group(rows,func,calc):
    bins=defaultdict(list)
    for r in rows:bins[str(func(r))].append(r)
    return {k:calc(rs) for k,rs in sorted(bins.items())}
def gap_bin(r):
    d=r['abs_margin']
    return 'missing' if d is None else '<0.1' if d<.1 else '0.1–<1' if d<1 else '1–<3' if d<3 else '3–5'
def extreme(r):
    return sum(x in (0,5) for x in r['digits'])
def analyze(rows):
    bysrc=defaultdict(list)
    for r in rows:bysrc[r['source']].append(r)
    same=sum(rs[0]['pred'] is not None and rs[0]['pred']==rs[1]['pred'] for rs in bysrc.values())
    def side(rs,key):
        chosen=[r for r in rs if r['pred'] is not None and r[key] is not None]
        return dict(eligible=sum(r[key] is not None for r in rs),strict=len(chosen),selected=sum(r['pred']==r[key] for r in chosen),when_truth_has_feature=viewstat([r for r in rs if r[key] is not None and r['winner']==r[key]]),when_foil_has_feature=viewstat([r for r in rs if r[key] is not None and r['winner']!=r[key]]))
    for r in rows:r['slot0']=0
    dual=[r for r in rows if r['correct_menu'] is not None]
    nums=[r for r in rows if r['delta'] is not None]
    def delta_cat(r):return 'delta=1' if r['delta']==1 else 'delta=2–10' if r['delta']<=10 else 'delta>=11'
    return dict(all=summarize(rows),by_family=group(rows,lambda r:r['family'],summarize),by_style=group(rows,lambda r:r['style'],summarize),by_type=group(rows,lambda r:r['typ'],summarize),numeric_delta=group(nums,delta_cat,summarize),delta_by_family=group(nums,lambda r:r['family']+' / '+delta_cat(r),summarize),view_margin=viewstat(rows),abs_margin_bins=group(rows,gap_bin,viewstat),greedy_extreme_directions_per_view=group(rows,extreme,viewstat),extreme_combinations=group(rows,lambda r:'/'.join(str(x) for x in sorted(r['digits'],key=lambda q:-1 if q is None else q)) if extreme(r)==2 else 'other',viewstat),digits=dict(Counter(x for r in rows for x in r['digits'])),digit_by_truth={k:dict(Counter(r[k+'_digit'] for r in rows)) for k in ('true','false')},true_and_false_u={k:dict(mean=mean([r[k+'_u'] for r in rows if r[k+'_u'] is not None]),median=median([r[k+'_u'] for r in rows if r[k+'_u'] is not None])) for k in ('true','false')},numeric_larger=side(nums,'high_slot'),slot0=side(rows,'slot0'),char_longer=side(rows,'char_larger'),token_longer=side(rows,'token_larger'),menu_first=dict(n=len(dual),strict=sum(r['menu_pick'] is not None for r in dual),selected=sum(r['menu_pick']==0 for r in dual),by_true_pos=group(dual,lambda r:r['correct_menu'],viewstat)),correct_by_true_label=group([r for r in rows if r['typ']=='discrete'],lambda r:r['true_value'],viewstat),constant_preference_sources=same)
def main():
    held={}
    for k in ('raw-held','cal-held','terminal-held'):
        rs=make_views('held',archive(k));held[k]=analyze(rs)
        assert held[k]['all']['both']==read(RUN/'verification/closed-check.json')['both_variants_correct'][k]['all']
        write(P/(k+'-views.json'),rs)
    raw=make_views('held',archive('raw-held'));end=make_views('held',archive('terminal-held'))
    held['terminal_minus_raw']=compare(end,raw)
    write(P/'held-errors.json',held)
if __name__=='__main__':main()
