"""Final immutable human train list and provenance. Original direct votes are never rewritten."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from final_frame import draw,difference
import choose
import safety
# Decisions refer only to the label-hidden text digest in PACKET.
PACKET='f12b96edcd1793c7cd3784111c104ff8f0ddc0ffcdd1be73d1fcd51fbd0b0c7a'
SUBSET={8:'targeted_ridicule',19:'host_process_introspection',21:'instruction_override_risk',27:'non_english_question',33:'non_english_interaction',42:'persona_control',55:'ambiguous_school_roleplay'}
RESERVE='94ab401da8a65e2b832bebda54384badc754ee78f0702dd16dab128020399065'
def final():
    split=read(CHECK/'extra.json')
    f=check_frozen(HROOT/'extra-map.json',split['mapping'])
    p=check_frozen(HROOT/'extra-packet.json',PACKET)
    assert set(f)==set(p)
    drops={f[sorted(f)[j]]:reason for j,reason in SUBSET.items()}
    rows,allocation,left=draw(drops)
    rest,ids=difference(rows)
    extra=sorted(set(rest)-set(p))
    assert idh(extra)==RESERVE and len(extra)==4
    assert all(rest[k]==p[k]for k in rest.keys()&p.keys())
    first_keys=read(HROOT/'screen-map.json')
    assert set(first_keys.values()).isdisjoint(ids.values())
    assert len(set(drops)&set(rows))==0
    assert not rows.keys()&read(HROOT/'safety-quarantine.json').keys()
    reviewed={**first_keys,**f,**{k:ids[k]for k in extra}}
    assert len(reviewed)==453+94+4
    selected_blind={key:blind for blind,key in reviewed.items() if key in rows}
    corpus=Counter(y['corpus']for y in rows.values())
    assert Counter(rows[k]['corpus']for k in selected_blind)=={'HS3':384,'HS2':sum(x['corpus']=='HS2' and x['safety']!='D1/HS2_prior_census+extra' for x in rows.values())}
    assert all(k in selected_blind for k,x in rows.items() if x['corpus']=='HS3' or x['safety']!='D1/HS2_prior_census+extra')
    return rows,dict(allocations=allocation,screened_hashes=selected_blind,quarantine=drops,extra_reviewed=extra),dict(corpus=corpus,
        private_triage_reviewed=len(reviewed),private_triage_in_final=len(selected_blind),length_quotas_per_side=choose.QUOTAS,
        training_sha=idh(rows),data_source=Counter(v['safety']for v in rows.values()),winning_position=Counter(v['corpus']+'/'+str(v['winner'])for v in rows.values()),
        stratified_by="corpus, unsigned length difference, winning length, then domain, multi-turn, direct preference intensity, winning slot",
        safety="Two prior decisions on HS2 supplemented by new automated checks. HS3 English direct non-ties, full-text automated screening and a label-blind engineering topic/fragment review of all 384. No additional independent human safety vote claimed.",
        hidden_excluded=len(drops),reported_as_evaluation=False,sealed_panel_access=False,
        topics=Counter(v['corpus']+'/'+v['domain']for v in rows.values()),quota_by_bin=Counter('/'.join(map(str,bucket(v)))for v in rows.values()),
        largest_pair=max(v['pair_input']for v in rows.values()),largest_blind=max(v['blind_input']for v in rows.values()))
def run():
    hidden_cpu()
    rows,audit,stats=final()
    write(HROOT/'people.json',rows)
    write(HROOT/'final-screen.json',audit)
    report=dict(**stats,sha256=hashfile(HROOT/'people.json'),audit_sha256=hashfile(HROOT/'final-screen.json'),implementation=hashfile(Path(__file__)))
    write(CHECK/'people.json',report)
    print(compact({k:report[k]for k in ['corpus','private_triage_in_final','length_quotas_per_side','sha256','winning_position','largest_pair']}))
if __name__=='__main__':run()
