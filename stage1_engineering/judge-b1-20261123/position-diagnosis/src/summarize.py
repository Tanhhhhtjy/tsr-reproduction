import sys, math
from collections import Counter,defaultdict
from pathlib import Path
from statistics import fmean,median
sys.path.insert(0,str(Path(__file__).parent))
from local import *

def groups(c):
    yield 'all'
    yield 'controls' if c['case_type']=='control' else 'failures'
    yield 'case='+c['case_type']
    yield 'winner_length='+c['winner_length']
    yield 'strength='+str(abs(c['preference_strength']))
    yield ('controls' if c['case_type']=='control' else 'failures')+'/winner_'+c['winner_length']
    yield 'case='+c['case_type']+'/winner_'+c['winner_length']

def decision(c,obs,scheme):
    first=obs['first_original'];literal=obs['literal']
    pick=first if literal==scheme[0] else 3-first if literal==scheme[1] else 0
    longer=1 if c['lengths'][0]>c['lengths'][1] else 2
    return dict(pick=pick,correct=pick==c['winner'],preferred_longer=float(pick==longer) if pick else .5,literal=literal,margin=obs['physical_margin'],z=obs['label_mass'],argmax=obs['top_token_text'],z_ab=sum(math.exp(obs['four_label_logits'][s]-obs['log_normalizer']) for s in 'AB'))

def describe(rs,scheme):
    by_order={}
    for order,directions in zip(['12','21'],zip(*(r['orders'] for r in rs))):
        ds=list(directions);n=len(ds)
        by_order[order]=dict(n=n,correct=sum(d['correct'] for d in ds),accuracy=fmean(d['correct'] for d in ds),prefers_original=dict(Counter(str(d['pick']) for d in ds)),literal_counts=dict(Counter(d['literal'] for d in ds)),exact_ties=sum(not d['pick'] for d in ds),preferred_longer_fraction=fmean(d['preferred_longer'] for d in ds),mean_signed_first_minus_second_logit=fmean(d['margin'] for d in ds),mean_abs_margin=fmean(abs(d['margin']) for d in ds),mean_label_mass=fmean(d['z'] for d in ds),min_label_mass=min(d['z'] for d in ds),median_label_mass=median(d['z'] for d in ds),max_label_mass=max(d['z'] for d in ds),mean_literal_AB_mass=fmean(d['z_ab'] for d in ds),vocab_argmax_counts=dict(Counter(d['argmax'] for d in ds)))
    return dict(n=len(rs),orders=by_order,combined_correct=sum(r['correct'] for r in rs),combined_accuracy=fmean(r['correct'] for r in rs),consistent=sum(r['consistent'] for r in rs),both_order_consistency=fmean(r['consistent'] for r in rs),both_order_correct=sum(r['consistent'] and r['correct'] for r in rs),both_order_wrong=sum(r['consistent'] and not r['correct'] for r in rs),both_order_literal_counts=dict(Counter(r['pattern'] for r in rs)),exact_combined_ties=sum(r['combined_pick']==0 for r in rs),combined_preferred_longer_fraction=fmean(r['preferred_longer'] for r in rs),mean_abs_combined_margin=fmean(abs(r['combined_margin']) for r in rs),mean_direction_preferred_longer_fraction=fmean(d['preferred_longer'] for r in rs for d in r['orders']),mean_label_mass_across_directions=fmean(d['z'] for r in rs for d in r['orders']))

def main():
    assert read(W/'forward-receipt.json')['forward_count']==340
    sample=read(W/'sample.json');groups_out={};rows=[]
    for scheme in ('AB','XY'):
        summaries=defaultdict(list)
        for c in sample['cases']:
            obs=read(W/'readouts'/f"{c['row']}.json")
            directions=[decision(c,v,scheme) for v in obs['directions'] if v['scheme']==scheme]
            a,b=directions; m=(a['margin']-b['margin'])/2;pick=1 if m>0 else 2 if m<0 else 0
            longer=1 if c['lengths'][0]>c['lengths'][1] else 2
            r=dict(row=c['row'],scheme=scheme,case_type=c['case_type'],winner=c['winner'],winner_length=c['winner_length'],strength=abs(c['preference_strength']),orders=directions,combined_margin=m,combined_pick=pick,correct=pick==c['winner'],consistent=(a['pick']==b['pick']!=0),pattern=a['literal']+'/'+b['literal'],preferred_longer=.5 if pick==0 else float(pick==longer))
            rows.append(r)
            for g in groups(c):summaries[g].append(r)
        groups_out[scheme]={g:describe(bucket,scheme) for g,bucket in sorted(summaries.items())}
    save('decisions.json',rows)
    save('results.json',dict(by_scheme=groups_out,group_scope='65 original order failures plus 20 stratified correct controls; subset not random from all validation',tie_handling='ties are errors for human correctness and non-consistent; preferred-longer descriptive tie weight 0.5',forward_count=340,external_api_calls=0,additional_api_usd=0,optimizer_steps=0,protocol_sha256=PROTO_SHA,sample_sha256=sha(W/'sample.json')))
if __name__=='__main__':main()
