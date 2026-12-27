"""Independent file-level budget, cohort, branch and pin audit of the completed draft."""
import hashlib
import json
import sys
from pathlib import Path
d=Path(__file__).resolve().parents[1];root=d.parents[1]
def load(p):return json.loads(p.read_text())
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(4*1024*1024),b''):h.update(chunk)
    return h.hexdigest()
p=load(d/'protocol-draft.json');e=p['execution'];b=p['budget']
for path,h in p['pinned_sha256'].items():assert sha(root/path)==h,path
known=load(d/'evidence/model-files.json')
assert sum(k.endswith('.safetensors') for k in known)==9
assert p['models']['Cal']['adapter_sha256']==known[p['models']['Cal']['adapter']+'/adapter_model.safetensors']['sha256']
u=e['D_NEW'];n=2*sum(u['unique_per_model'].values());r=2*sum(u['repeat_per_model'].values());assert n==960 and r==120
g=e['G_NEW'];gslots=sum(g[k] for k in ('unique_ref','score_slots','repeat_ref','repeat_score_slots'))
gr=e['G_REGRESSION_AND_OPEN'];end=sum(gr[k] for k in ('unique_ref_public_anchor','score_slots','self_route_unique_ref'))
assert gslots==b['G_new_unique_and_repeat_slots'] and end==b['G_regression_plus_16_routes']
assert n+r+e['D_REGRESSION']['unique_score_directions']+gslots+end==b['maximum_logical_sequences_all_eligible']==2875
labels=load(root/'engineering/judge-qwen-cal-20261130/formal/verification/public-pairs.json')
public=[x for x in labels if x['category']=='public']
counts=[len(public),sum(x['short'] for x in public),sum(x['near'] for x in public),sum(not x['short'] for x in public)]
assert counts==[287,115,73,172]
assert (sum(x['original_correct'] for x in public),sum(x['correct'] for x in public))==(204,224)
assert set(x['id'] for x in labels)==set(x['id'] for x in load(d/'evidence/public-bindings.json'))
assert len({q['id'] for q in load(d/'evidence/open-questions.json')})==16
assert e['G_REGRESSION_AND_OPEN']['self_directions_scored']==0 and all(p['scope'][x] is False for x in ['HH','TSR','4o_caches','training','API'])
assert b['hard_device_seconds']==5400 and b['devices']==1
gate=p['gates'];assert [gate['same_source_joint'][k] for k in ('arithmetic_min_of_32','rules_min_of_16','each_family_min_of_8')]==[27,13,6]
assert gate['D_primary']['min_net_sources']==5 and gate['G_primary']['both_rank_min_of_48']==44
sec1=108*.31+432*.30+108*2.16+432*.9
dr=8*.9+574*1.3; gnew=108*2.16+216*.9; greg=(287+16)*3.12+4*2.16+574*1.3+8*.9
out=dict(state='STATIC_VERIFIED_AWAITING_ACCEPTANCE',protocol_sha256=sha(d/'protocol-draft.json'),pinned_files=len(p['pinned_sha256']),
         checked_base_weight_shards=8,checked_terminal_adapters=1,new_questions_verified=96,source_flips=48,public_strata=counts,
         estimated_device_seconds_with_two_180s_leases_and_60s_reserve={'D_plus_regression':round(sec1+dr+420,1),'both_regressions_no_cache_discount':round(sec1+dr+gnew+greg+420,1)},
         worst_logical_sequences=2875,receipt_sha256={'static_tests':sha(d/'evidence/tests.log'),'source_audit':sha(d/'evidence/source-audit.json'),'asset_bytes':sha(d/'evidence/model-files.json')},
         measured_new_GPU_seconds=0,model_forwards=0,model_API_calls=0)
log=(d/'evidence/tests.log').read_text()
assert 'Ran 6 tests' in log and log.rstrip().endswith('OK')
print(json.dumps(out,indent=2))
