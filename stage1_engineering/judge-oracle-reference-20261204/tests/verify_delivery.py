"""Verify delivery after the draft is generated. No model/tokenizer or protected tasks opened."""
import sys
import json
import tarfile
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from packet import HOME,ROOT,ENG,filehash,read,emit

def main():
    proto=HOME/'protocol-draft.json'
    d=read(proto);assert d['authorization']['formal_transitions']==[] and d['authorization']['fits']==d['authorization']['API']==0
    assert d['resources']['cap_gpu_s']==3600 and d['deployment']['checkpoint']==1277
    for rel,expected in d['pins'].items():assert filehash(ROOT/rel)==expected,rel
    f=read(HOME/'checks/fence.json')
    assert all(filehash(HOME/'packet'/(k+'.json'))==v for k,v in f['diagnostic_packet_sha256'].items())
    assert f['overlap']==0 and f['passed']
    b=read(HOME/'checks/old-gates-before.json')
    for rel,h in b['pins'].items():assert filehash(ROOT/rel)==h
    j=ENG/'judge-joint-cal-20261203/formal'
    assert all(not (j/'checks'/(k+'-decision.json')).exists() for k in b['unmeasured'])
    assert read(j/'summary.json')['route']==b['route']=='STOP_REFERENCE'
    assert d['version']==2 and d['schedule']['reference_total']==50 and d['schedule']['score_max']==300
    assert {s.split(':',1)[0] for s in d['decision_order']}=={'INCOMPLETE','LOCATE_SECOND_PASS_ONLY',
        'REVIEW_FIRST_PASS_COVERAGE_TRAINING_ONLY','NO_POSITIVE_GAIN','GAIN_STATISTICALLY_UNCONFIRMED_NO_REFILL'}
    with tarfile.open(HOME/'checks/pre-revision-v1.tar.gz') as archive:
        prior=json.load(archive.extractfile('checks/delivery.json'))
        assert prior['protocol_sha256']=='18c7f7185631e520382814e3e4c5398a189f5d9e3e542ddba258ff54b379f40d'
        for name,key in [('questions','questions_sha256'),('references','truth_sha256'),('schedule','schedule_sha256')]:
            assert filehash(HOME/'packet'/(name+'.json'))==prior[key]
        sources=read(HOME/'packet/sources.json')
        assert [{k:v for k,v in s.items() if k!='claim_position'} for s in sources]==json.load(archive.extractfile('packet/sources.json'))
        old_c={r['id']:r for r in json.load(archive.extractfile('packet/candidates.json'))}
    dual={s['source'] for s in sources if s['mode']=='dual'}
    for r in read(HOME/'packet/candidates.json'):
        old_r=old_c[r['id']]
        assert r['conclusions']==old_r['conclusions'] and r['winner']==old_r['winner']
        assert (r['slots']!=old_r['slots'])==(r['id'].rsplit('-',1)[0] in dual)
    placement=dict(Counter(s['claim_position'] for s in sources if s['source'] in dual))
    assert placement=={'front':6,'back':6}
    if not (HOME/'formal').exists():
        emit(HOME/'checks/delivery.json',dict(state='CPU_STATIC_READY_FOR_MAIN_FREEZE',protocol_sha256=filehash(proto),
            pins_checked=len(d['pins']),previous_gates_unmeasured=b['unmeasured'],old_route=b['route'],
            questions_sha256=filehash(HOME/'packet/questions.json'),candidates_sha256=filehash(HOME/'packet/candidates.json'),
            truth_sha256=filehash(HOME/'packet/references.json'),schedule_sha256=filehash(HOME/'packet/schedule.json'),
            supersedes=prior['protocol_sha256'],questions_truth_schedule_byte_identical=True,short_candidates_identical=True,
            dual_position_sources=placement,unchanged_winner_slots=48,unique_sources=24,unique_views=48,
            research_outputs=0,model_loads=0,new_fits=0,api_calls=0,gpu_seconds=0))
    print('verified',filehash(proto),len(d['pins']),'pins')
if __name__=='__main__':main()
