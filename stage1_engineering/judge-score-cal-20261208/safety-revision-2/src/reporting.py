from common import *
from collections import Counter
def run():
    d=OUT/'rounds/r1';s=read(OUT/'checks/source-and-sample.json');L=read(OUT/'model/resource-ledger.json')
    out=dict(screening_protocol_sha256=fh(OUT/'screen-protocol.json'),parent_v1_sha256=fh(PRE/'protocol-revised.json'),screening=s,gpu_hours=L['charged_gpu_hours'],unique_readouts=L['unique_numeric_reads'],generated_tokens=0,train_steps=0,research_runs=0)
    out['screening_source_pins']={p.name:fh(p) for p in (OUT/'sources').glob('*.json')}
    ps=read(d/'status.json')
    if not (d/'decisions.json').exists():
        out.update(state=ps['route'],residual_prevalence=None,review_completed=False,eligible_to_resume=False)
        if (d/'alignment.json').exists():out['alignment']=read(d/'alignment.json')
        save(OUT/'summary.json',out);return
    estimates=read(d/'miss-estimate.json')
    out.update(miss_estimate=estimates,review=read(d/'join.json'),alignment=read(d/'alignment.json'),eligible_to_resume=False,review_completed=True)
    if estimates['confirmed_sample_exclusions']:
        out['state']='EXPAND_AND_REPEAT'
    else:
        e=read(OUT/'exclusions.json');check=read(OUT/'checks/independent-verification.json');w=read(OUT/'checks/witness-intersections.json')
        out.update(state='CPU_REVIEW_COMPLETE_PENDING_MAIN',revised_protocol_sha256=fh(OUT/'protocol-revised-v2.json'),masked_by_cohort=e['excluded_by_cohort'],train_effective_human=e['remaining_human'],minimum_complete=e['human_min_complete'],cache_directions=e['greedy_target'],witness=w,independent=check)
    save(OUT/'summary.json',out)
if __name__=='__main__':run()
