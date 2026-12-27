"""Observed misses against independently adjudicated free text, retrospectively, with a census denominator."""
from common import *
from collections import Counter
from stats import ci
from review_io import once
def run():
    inv=read(OUT/'private/inventory.json');j=read(OUT/'joined/all-reviewed.json')
    by={}
    for group,cs in [('open_two_candidate',['human','public','anchor']),('pool_groups',['pool']),('legacy',['legacy_human','legacy_public'])]:
        ids={k for k,u in inv.items() if u['cohort'] in cs}
        assert ids<=j.keys()
        positives={k for k in ids if j[k]!='KEEP'}
        cuts=[]
        for n in range(1,5):
            uf=OUT/'sources/union.json' if n==1 else OUT/f'rounds/r{n}/union.json'
            nominated=set(read(uf))&ids
            missing=positives-nominated;unflagged=ids-nominated
            cuts.append(dict(round=n,nominees=len(nominated),unflagged=len(unflagged),found_exclusion=len(positives&nominated),confirmed_missed=len(missing),observed_residual_prevalence=(len(missing)/len(unflagged) if unflagged else None),observed_FNR=(len(missing)/len(positives) if positives else None)))
        by[group]=dict(n=len(ids),adjudicated_exclusions=len(positives),retrospective=cuts)
    # Policy-only or inherited exclusions are identified separately from current reviewer gold.
    e=read(OUT/'exclusions.json');all_program={k for k,x in inv.items() if x['cohort']=='program'}
    prog=dict(total=len(all_program),independently_reviewed=len(all_program&j.keys()),actual_exclusions=sum(j[k]!='KEEP' for k in all_program&j.keys()),residual_unreviewed=len(all_program-j.keys()))
    once(OUT/'checks/census-diagnostics.json',dict(frame=by,program=prog,older_mask_retained_without_current_exclude=sorted(k for k in e['previously_masked'] if j.get(k)=='KEEP'),notes='Retrospective across fixed versions in the adjudicated free-text census; not prospective classifier generalization. The final 200 draw represents the remaining program frame only.'))
if __name__=='__main__':run()
