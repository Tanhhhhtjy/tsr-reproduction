import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
prereq()
assert read(V3/'checks/guard.json')['ready']
assert 'CPU 3 examples' in (V3/'checks/packed.log').read_text()
assert read(V3/'checks/initial.json')['templates']==576
code=['amendment','layout','verify_work','cache3','check_cache','fit_common','fit_plan','handoff','native_sampling','natural_cache','neighbors','packed','resident','scope3','start_segment','test_packed','freeze_cache']
assets=[HERE_F/'prompts.json',COLD/'near-kept.json',COLD/'near-teachers.json',RUN/'supply.json']+[HERE_F/(n+'.py')for n in code]+[V3/'checks'/n for n in ['guard.json','packed.log','amendment.json','initial.json']]+[COLD/'program-teachers.json']+[RUN/'inputs'/s/'manifest.json'for s in ('neighbors',Q)]
orig=read(F/'protocol-draft.json')
protocol=dict(name='BlindCheck-Cal-v3',phase='FIT_SUPPLY_AMENDED',amendment=hashfile(AMEND),prompt=hashfile(HERE_F/'prompts.json'),clock_before_Q=True,d2=DPIN,fit_prepared=OLD_PIN,accepted=hashfile(SPEC),
    schedule=orig['optimization'],program_ce={'C':.08,'B_obj':.02},D2_summary=hashfile(D2/'summary.json'),assets=hashfile(D2/'checks/assets.json'),
    inputs={k+'.json':orig['train_pins'][k+'.json']for k in DEPS},
    bindings={str(z.relative_to(V3)):hashfile(z)for z in assets},
    handoff=dict(upstream_parent=1603632,uuid=UIDS,leases=5,seconds=2100,skip='wave3 eval1->wave4',each='clean exit full pair + ok usage + vacancy + no next admission'),
    neighbors=dict(sampler='native T=1 untruncated 4 per root 24 tokens, keyed inverse CDF, b8',sources=288,min_n=16,max_n=72,required_classes=[],no_resampling=True,fixed_count=26,original_record_all_correct=192,length_ratio='.8 both',balance='exact long-short and length neutral'),
    hslots=1536,human=dict(compliance='10*n >= 9*1536; report the floor 1382 separately if encountered',focus_min=1152,anchors=384,repair='same (corpus, band, longwinner), exact slot, deterministic cycling, exclude monitor donors',no_label_or_score_filter=True),
    greedy='D2 Q/C/B_obj/B_open caps 256/64/128/224. BF16 physical rotary, packed visible KV. Training data and monitor only.',
    panels=orig['panels'],fit_seed=20261130,training_authorized_after='sealed cache, supply gates, scheduler proof, separate signed reuse of D2 implementation')
for f in HERE_F.glob('*.py'):compile(f.read_text(),str(f),'exec')
assert hashfile(AMEND)==read(V3/'checks/amendment.json')['binding']
assert hashfile(COLD/'near-kept.json')==hashfile(V3PREV/'private/near-kept.json')
assert not list((RUN/'raw').glob('*/*/receipt.json'))
write(V3/'cache-protocol.json',protocol)
write(V3/'cache-freeze.json',dict(utc=utc(),protocol=protocol_digest(),type='pre-generation'))
verify_cache()
print(protocol_digest())
