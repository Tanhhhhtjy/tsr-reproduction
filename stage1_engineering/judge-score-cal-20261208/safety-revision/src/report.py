from collections import Counter
from corpus import *
def main():
    panels=read(OUT/'checks/coverage.json')
    a=read(OUT/'checks/blind-alignment.json');j=read(OUT/'checks/join.json')
    e=read(OUT/'exclusions.json');scr=read(OUT/'checks/screen.json')
    hist=read(OUT/'historical-audit.json');hd=read(OUT/'historical-dispositions.json')
    seen=read(OUT/'historical-flagged-receipts.json');blocked=set(e['excluded_units'])
    active=sum(r['visible_field_hit'] for r in seen if r['case'] in blocked)
    assert fh(OUT/'protocol-revised.json') in (OUT/'checks/reproduction.log').read_text()
    counts=Counter(r['id'].split('/')[0] for r in read(OUT/'screened-flags.json'))
    t=read(OUT/'checks/independent.json');assert t['verified']
    x=dict(status='CPU_REVISION_READY_AWAIT_MAIN',protocol_sha256=fh(OUT/'protocol-revised.json'),
           parent_route='INCOMPLETE / INPUT_SAFETY',parent_frozen_sha256=fh(BASE/'protocol.json'),
           required_direction_count=13208,training_input_directions=12514,flagged_units=counts,
           two_complete_reviews=a['n'],same_retain_exclude=a['same_disposition'],same_code=a['exact_agreement'],third_blind_cases=j['resolved'],
           excluded_units=e['cohort_exclusions'],excluded_direction_count=len(e['excluded_direction_ids']),human=panels['human'],
           program=panels['program'],eval=panels['eval'],safe_greedy_training_directions=e['remaining_greedy_directions'],
           batch_witness_delta=read(OUT/'checks/batch-delta.json')['changed'],public_controls=read(OUT/'checks/public-cohort.json')['admitted'],
           prior_generations_verified=hist['n'],prior_generations_belonging_to_excluded_units=sum(z['directions_in_final_excluded_units'] for z in hd['studies'].values()),
           prior_excluded_membership_with_visible_lexical_hit=active,prior_outputs_safety_not_graded=True,
           fresh_closed=read(OUT/'checks/sealed-closed.json')['status'],cpu_tests=12,technical_readback='two views of one human question have only NFC representation differences, identical after screen normalization',
           gpu_seconds=0,cache_rows=0,fits=0,external_research_api=0)
    write(OUT/'summary.json',x)
if __name__=='__main__':main()
