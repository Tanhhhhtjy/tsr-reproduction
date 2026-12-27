"""Compute all statistics from the independent CPU readouts, retaining source and view transitions."""
from pathlib import Path
from collections import Counter,defaultdict
from statistics import mean
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import numpy as np
from scipy.stats import binomtest
def distribution(vals):
    a=[v for v in vals if v is not None]
    if not a:return dict(n=0,missing=len(vals))
    qs=dict(zip(('min','q10','q25','median','q75','q90','max'),map(float,np.quantile(a,[0,.1,.25,.5,.75,.9,1]))))
    return dict(n=len(a),missing=len(vals)-len(a),mean=mean(a),**qs)
def health(d):
    vals=list(d.values())
    return dict(n=len(vals),format_valid=sum(v['u'] is not None for v in vals),end_reasons=dict(Counter(v['stop'] for v in vals)),natural_final_line_eos=sum(v['terminal_line'] and v['stop']=='EOS' for v in vals),multiple=sum(v['number_of_marks']>1 for v in vals),length=distribution([v['n'] for v in vals]),valid_score_index=distribution([v['mark'] for v in vals]),Z_valid=distribution([v['Z'] for v in vals]))
def paired(a,b):
    g=sum(x and not y for x,y in zip(a,b));l=sum(y and not x for x,y in zip(a,b));nd=g+l
    return dict(n=len(a),probe=sum(a),baseline=sum(b),gain=g,loss=l,both=sum(x and y for x,y in zip(a,b)),neither=sum(not x and not y for x,y in zip(a,b)),p_two=binomtest(g,nd,.5).pvalue if nd else 1.,p_greater=binomtest(g,nd,.5,alternative='greater').pvalue if nd else 1.)
def compare(rows):
    pairs=defaultdict(list)
    for r in rows:pairs[r['source']].append(r)
    assert all(len(v)==2 and {r['variant'] for r in v}=={0,1} for v in pairs.values())
    return dict(views=paired([r['correct'] for r in rows],[r['baseline_correct'] for r in rows]),sources=paired([all(r['correct'] for r in v) for v in pairs.values()],[all(r['baseline_correct'] for r in v) for v in pairs.values()]))
def call(us,w):return all(v is not None for v in us) and us[w]>us[1-w]
def route(n,v):
    if n>=96 and 100*v>=95*768:return 'HIGH'
    if n<=50 or 100*v<80*768:return 'LOW'
    return 'INTERMEDIATE'
def main():
    pin=package_pin();r=read(P/'readouts.json');assert sha(P/'readouts.json')==read(P/'verification.json')['readouts_sha256']
    lab=read(P/'truth.json');base=read(RUN/'checks/raw-held-values.json');assert sha(RUN/'checks/raw-held-values.json')==read(RUN/'checks/raw-held-seal.json')['values']
    assert set(base)=={k for k,v in r.items() if v['group']=='closed'}
    rows=[];anchors=[];used=[];truths={'true':[],'false':[]}
    for d in lab:
        ks=d['keys'];used+=ks;w=d['winner_slot'];us=[r[k]['u'] for k in ks]
        entry=dict(d,utilities=us,correct=call(us,w),missing=any(u is None for u in us),exact_tie=us[0] is not None and us[0]==us[1])
        if d['group']=='anchor':
            anchors.append(entry);continue
        baseus=[base[k]['u'] for k in ks];entry.update(baseline_correct=call(baseus,w),baseline_utilities=baseus)
        rows.append(entry)
        for tag,i in [('true',w),('false',1-w)]:truths[tag].append(r[ks[i]])
    assert len(rows)==384 and len(anchors)==4 and len(used)==len(set(used))==776
    overall=compare(rows);assert overall['views']['baseline']==231 and overall['sources']['baseline']==44
    summaries={}
    for field in ('family','style','label_type'):
        groups=defaultdict(list)
        for row in rows:groups[row[field]].append(row)
        summaries[field]={name:compare(v) for name,v in sorted(groups.items())}
    sections={g:health({k:v for k,v in r.items() if v['group']==g}) for g in ('closed','anchor')}
    distributions={}
    for tag,rr in truths.items():
        nums=[v['u'] for v in rr];bins=Counter(min(4,int(x)) for x in nums if x is not None)
        distributions[tag]=dict(utility=distribution(nums),bins_left_inclusive_including_five=[bins[i] for i in range(5)],greedy_digits=dict(Counter(str(v['digit']) for v in rr)))
    ledger=read(P/'resource-ledger.json');assert all(row['utc_end'] for row in ledger['leases'])
    seal(P/'per-view.json',rows+anchors)
    summary=dict(protocol=pin,supplementary_analysis='supplement.json',missing_format_by_group=read(P/'format-forensics.json')['counts'],route=route(overall['sources']['probe'],sections['closed']['format_valid']),overall=overall,by=summaries,health=sections,distributions=distributions,mechanical=anchors,closed_incomplete_views=sum(v['missing'] for v in rows),closed_exact_ties=sum(v['exact_tie'] for v in rows),total_seconds=ledger['total_seconds'],readout_verification=sha(P/'verification.json'),source='revealed 192-source development packet',extra_fits=0,external_api_calls=0)
    write(P/'summary.json',summary)
    return summary
if __name__=='__main__':main()
