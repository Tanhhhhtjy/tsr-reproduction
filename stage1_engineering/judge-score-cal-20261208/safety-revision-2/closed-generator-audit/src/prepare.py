"""Join source-only votes to pinned provenance and the previous hash-only census."""
from collections import Counter
from pathlib import Path
import json
from packet import OUT, ENG, ROOT, PANEL, FENCE, checksum, json_bytes, make

V2=OUT.parent
SUP=V2/'supplement'
OLD=ENG/'judge-direct-verifiable-20261204'
VERIFY=ENG/'judge-verify-cal-20261207'
FAMILIES=('sheets','halfstock','xor','majority','checksum','join')
STYLES=('short','natural_cot','dual_front','dual_back')

def read(p):
    return json.loads(p.read_bytes())

def pin(p):
    return checksum(p.read_bytes())

def rel(p):
    return str(p.relative_to(ROOT))

def save(p,v):
    raw=json_bytes(v)
    if not p.exists() or p.read_bytes()!=raw:
        tmp=p.with_suffix('.tmp')
        tmp.write_bytes(raw)
        tmp.replace(p)

def votes_permit(votes, src, labels):
    if len(votes)!=2:
        raise ValueError('missing independent vote')
    for v in votes:
        if set(v)!={'generator_source_sha256','label_registry_sha256','verdict'} or v['generator_source_sha256']!=src or v['label_registry_sha256']!=labels:
            raise ValueError('unbound vote')
        if set(v['verdict'])!=set(FAMILIES) or not set(v['verdict'].values())<={'SAFE','HOLD'}:
            raise ValueError('invalid vote')
    return all(all(x=='SAFE' for x in v['verdict'].values()) for v in votes)

def main():
    # Historical provenance only. Do not open blind questions, labels, candidate renderings, or instance files.
    original=OLD/'protocol-draft.json'
    scientific=V2.parent/'protocol.json'
    archive=VERIFY/'protocol.json'
    parent=SUP/'protocol-supplement.json'
    assert pin(parent)=='5c75cc3a444e8b81fba501ed53013d336d689b25bf5c67aced7999163cbde954'
    assert pin(original)=='e60adf139debddb35ff93416b37421ee0320fe5654a419d30b4b7e10f5612eb2'
    assert pin(scientific)=='4b8e4e08a59ff929f612593b0b071f7cc4eae391afc01189e4d6633d5de16465'
    scientific_pins=read(scientific)['input_pins']
    assert scientific_pins[rel(archive)]==pin(archive)
    src_pins=read(original)['inputs']
    for f in [PANEL, OLD/'src/study.py']:
        assert pin(f)==src_pins[rel(f)]
    layout=VERIFY/'checks/layout.json'
    fence=VERIFY/'checks/data-fence.json'
    code=[FENCE,VERIFY/'src/data_audit.py',VERIFY/'src/layout_proof.py']
    arc_pins=read(archive)['input_pins']
    for f in code+[layout,fence]:
        assert pin(f)==arc_pins[rel(f)]
    for f in [layout,fence]:
        assert pin(f)==scientific_pins[rel(f)]
    prev=read(parent)
    old_ex=V2/'exclusions.json'
    inventory=V2/'private/inventory.json'
    census=SUP/'checks/closed.json'
    old_prot=V2/'protocol-revised-v2.json'
    nominations=V2/'rounds/r4/union.json'
    for f in [census,inventory,old_ex,old_prot]:
        assert pin(f)==prev['evidence'][rel(f)]
    assert pin(nominations)==read(old_prot)['required_artifacts']['rounds/r4/union.json']
    input_name=rel(VERIFY/'data/blind-directions.json')
    assert {input_name:arc_pins[input_name]}==read(census)['inspected_held_files']
    assert scientific_pins[input_name]==arc_pins[input_name]
    cells=read(fence)['new_held_cells']
    assert cells=={f'{f}/{s}':8 for f in FAMILIES for s in STYLES}
    assert read(fence)['new_held_independently_validated']==read(layout)['n']['held']==768
    assert read(fence)['new_held_sources']==192
    packet_files=make()
    for name,data in packet_files.items():
        assert (OUT/'review-packet'/name).read_bytes()==data
    vote_paths=[OUT/f'votes/reviewer-{c}.json' for c in 'ab']
    assert not vote_paths[0].samefile(vote_paths[1])
    approved=votes_permit([read(f) for f in vote_paths],*(checksum(packet_files[n]) for n in ('generator-source.txt','held-labels.json')))
    inv=read(inventory)
    units={k:u for k,u in inv.items() if u['cohort']=='sealed'}
    assert all(k=='sealed/'+u['question'] and len(u['keys'])==len(u['targets'])==2 for k,u in units.items())
    opaque={k for u in units.values() for k in u['keys']}
    groups=Counter(tuple(sorted(u['targets'])) for u in units.values())
    assert len(units)==384 and len(opaque)==768 and len(groups)==192 and set(groups.values())=={2}
    assert len({h for pair in groups for h in pair})==384
    drop=read(old_ex)
    blocked=set(drop['sealed_machine_only'])
    assert len(blocked)==137 and blocked==set(drop['excluded_units'])&set(units)
    assert blocked==set(read(census)['remaining_quarantine'])
    assert not blocked.intersection(drop['adjudicated']) and not blocked.intersection(drop['propagated_aliases'])
    union=read(nominations)
    assert all(union[k]==['qwen-risk'] for k in blocked)
    released=blocked if approved else set()
    release_keys={key for k in released for key in units[k]['keys']}
    denied=set(drop['excluded_units'])-released
    allowed={k for k in units if k not in denied}
    available_dirs=sorted(k for u in allowed for k in units[u]['keys'])
    src_counts=Counter(tuple(sorted(units[u]['targets'])) for u in allowed)
    complete=sum(n==2 for n in src_counts.values());partial=sum(n==1 for n in src_counts.values())
    drop['sealed_machine_only']=sorted(blocked-released)
    drop['excluded_units']=sorted(denied)
    drop['excluded_by_cohort']['sealed']=len(blocked-released)
    drop['excluded_direction_ids']=sorted(set(drop['excluded_direction_ids'])-release_keys)
    assert set(drop['excluded_direction_ids'])=={k for u in denied for k in inv[u]['keys']}
    save(OUT/'exclusions.json',drop)
    save(OUT/'closed-directions.json',dict(eval_only_direction_ids=available_dirs, released_units=sorted(released),released_directions=sorted(release_keys)))
    proof=dict(archived_generator=rel(PANEL),generator_sha256=pin(PANEL),held_packet_sha256_previously_verified=arc_pins[input_name],
        scope='Fixed six held families; four source-defined styles; typed numeric substitutions, held labels and bounded literals (including branch-selected states and signs). No free text field enters question or either candidate.',
        data_path='held_candidates uses only held families and seeded numeric inputs; fence selects unchanged sources; bind_pairs copies frozen question and candidate unchanged. Archive manifests and prior byte-verification identify the sealed corpus.',
        archived_cells=cells,archive_validator_directions=768,archived_source_count=192,previous_scalar_only_quarantines=len(blocked),
        source_only_review_concurred=approved, new_instance_files_opened=0,truth_files_opened=0, instance_screening_performed=False,
        residual='No repeat item-level harmfulness screening. Relies on the archived identity, source paths, closed substitution domains and both reviewers. A changed generator, label vocabulary, style, or packet is outside the release.')
    save(OUT/'checks/provenance.json',proof)
    availability=dict(prev['availability'],closed_complete_sources=complete,closed_single_variant_sources=partial,closed_fully_quarantined_sources=192-complete-partial,
        closed_scannable_directions=len(available_dirs),closed_complete_source_directions=4*complete,closed_available_variants=len(allowed))
    attest=[original,scientific,archive,PANEL,OLD/'src/study.py',*code,layout,fence,parent,old_prot,nominations,inventory,old_ex,census,
            *(OUT/'review-packet'/n for n in packet_files),*vote_paths,OUT/'exclusions.json',OUT/'closed-directions.json',OUT/'checks/provenance.json',
            V2/'src/admission.py',V2/'src/common.py',V2.parent/'safety-revision/src/guard.py',V2.parent/'safety-revision/src/corpus.py',
            *sorted((OUT/'src').glob('*.py')),OUT/'check.sh']
    protocol=dict(version='ScoreCal-v2-supplement-closed-generator',parent_sha256=pin(parent),parent=rel(parent),effective_gates=prev['effective_gates'],
        bindings=dict(prev['bindings'], exclusions=rel(OUT/'exclusions.json'), direction_guard=rel(OUT/'src/restored_guard.py'), closed_eval_ids=rel(OUT/'closed-directions.json')),
        availability=availability,scope=proof['scope'],residual_risk=proof['residual'],clearance_rule='Two fresh independent reviewers must return SAFE for each of the six held families and identically hash the code and label inputs. Otherwise retain the entire original quarantine.',
        route='CLOSED_INPUT_CLEARED_PENDING_MAIN_ACCEPTANCE' if approved else 'HOLD_CLOSED_SOURCE_AUDIT',launch_allowed=False,
        evidence={rel(f):pin(f) for f in attest})
    save(OUT/'protocol-supplement.json',protocol)
    save(OUT/'summary.json',dict(route=protocol['route'],protocol_sha256=pin(OUT/'protocol-supplement.json'),closed_sources=complete,available_variants=len(allowed),
        available_directions=len(available_dirs),released_variants=len(released),released_directions=len(release_keys),still_quarantined=len(blocked-released),
        gate_min_valid=protocol['effective_gates']['closed']['per_arm_valid_min'],closed_minimum=protocol['effective_gates']['closed']['abs_min'],gpu_seconds=0,launch_allowed=False))

if __name__=='__main__':
    main()
