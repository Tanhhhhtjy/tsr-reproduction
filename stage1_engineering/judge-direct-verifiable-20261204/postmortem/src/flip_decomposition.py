from pathlib import Path
from collections import defaultdict,Counter
from statistics import median,mean
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def process(rows):
    sources=defaultdict(list)
    for r in rows:sources[r['source']].append(r)
    by={}
    for s,rs in sources.items():
        x,y=sorted(rs,key=lambda r:r['variant'])
        assert x['winner']!=y['winner']
        if None in (x['margin'],y['margin']):continue
        c=(x['margin']+y['margin'])/2;b=(x['margin']-y['margin'])/2
        flags=int(x['correct'])+int(y['correct'])
        assert (flags==2)==(c>abs(b))
        if x['margin']!=0 and y['margin']!=0:assert (flags==0)==(c < -abs(b))
        by[s]=dict(matched_truth=c,fixed_candidate=b,correct_views=flags)
    return dict(n=len(by),median_abs_truth_component=median(abs(a['matched_truth']) for a in by.values()),median_abs_fixed_component=median(abs(a['fixed_candidate']) for a in by.values()),median_signed_truth_component=median(a['matched_truth'] for a in by.values()),larger_fixed_than_truth=sum(abs(a['fixed_candidate'])>abs(a['matched_truth']) for a in by.values()),by_source=by)
def main():
    result={k:process(read(P/(k+'-views.json'))) for k in ('raw-held','cal-held','terminal-held')}
    x=read(P/'raw-held-views.json');y=read(P/'terminal-held-views.json')
    assert [r['view'] for r in x]==[r['view'] for r in y]
    matched=dict(Counter(('R' if a['correct'] else 'W')+('R' if b['correct'] else 'W') for a,b in zip(x,y)))
    result['raw_to_terminal_view_transitions']=matched
    media={}
    for k in ('raw-held','cal-held','terminal-held'):
        v=read(P/(k+'-views.json'));g=sorted(r['abs_margin'] for r in v);media[k]=dict(lower_middle=g[191],upper_middle=g[192],standard_median=median(g),median_signed=median(r['margin'] for r in v))
    result['median_conventions']=media
    token=[r for r in y if r['token_diff']];result['unequal_tokens_truth_labels']=dict(Counter((r['true_value']+' '+str(r['token_diff'])) for r in token))
    write(P/'flip-decomposition.json',result)
if __name__=='__main__':main()
