"""Read-only second check of materialized inputs and frozen contract. --record writes one receipt."""
import argparse
import os
import sys
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def verify():
    pr=read(V/'protocol.json');old=read(OLD/'protocol-draft-v2.json')
    for file,digest in pr['pins'].items():
        if sha(ROOT/file)!=digest:raise ValueError('pin mismatch: '+file)
    assert pr['model']==old['model'] and pr['training']['optimizer']==old['training']['optimizer'] and pr['training']['adapter']==old['training']['adapter']
    for key in ('reference','ranking','regression','pool'):assert pr['gates'][key]==old['gates'][key]
    assert pr['training']['loss']==dict(objective_CE=.4,OPEN_CE=.4,dialogue_full_vocab_KL=.1,Cal_D_full_vocab_KL=.1)
    assert [pr['training'][k] for k in ['fits_max','relative_steps','eligible_relative_step','epochs','microbatch']]==[1,80,80,2,1]
    obj=read(P/'objective.json');pub=read(P/'public.json');corpus={r['id']:r for r in pub+obj};stage=read(E/'packets.json')
    oldroots={r['source_group'] for r in read(OLD/'evidence/open-intake.json')};oldroots|={r['root_id'] for r in read(PILOT/'withheld/selection.json')}
    assert not oldroots.intersection(r['source'] for r in pub)
    assert len(corpus)==1217 and len(set(r['source'] for r in pub))==725 and len(set(r['source'] for r in obj))==372
    orders=[];blindsets=[]
    for role in ['a','b']:
        p=P/f'staged-{role}.jsonl';m=P/f'map-{role}.jsonl'
        assert sha(p)==stage['info'][role]['packet'] and sha(m)==stage['info'][role]['mapping']
        packet=lines(p);maps=lines(m);index={r['blind_id']:r for r in maps};ids=[]
        assert len(packet)==len(maps)==len(index)==len({r['blind_id'] for r in packet})==1217
        for v in packet:
            assert set(v)=={'blind_id','question'}
            item=index[v['blind_id']];r=corpus[item['id']]
            assert h(v['question'])==item['question_sha256']==h(r['question']) and v['question']==r['question']
            ids.append(r['id'])
        assert set(ids)==corpus.keys()
        orders.append(ids);blindsets.append(set(index))
    assert orders[0]!=orders[1] and not blindsets[0]&blindsets[1] and P.stat().st_mode&0o077==0
    sources=defaultdict(list)
    for r in obj:sources[r['source']].append(r)
    for rs in sources.values():
        assert len({r['split'] for r in rs})==1
        if len(rs)==2:assert [r['variant'] for r in rs]==[0,1] and {r['slot'] for r in rs}=={0,1} and rs[0]['candidates']==rs[1]['candidates'] and rs[0]['gold']!=rs[1]['gold'] and len(rs[0]['gold'])==len(rs[1]['gold'])
        else:assert len(rs)==1 and rs[0]['split'] in ('train','dev')
    counts=Counter((r['split'],r['bucket']) for r in pub)
    for (s,b),n in counts.items():assert n==pr['data']['proposal_per_bucket'][s]
    assert len(counts)==25
    creative=sum(r['cue'] and r['split']=='train' and r['bucket']=='creative' for r in pub)
    assert creative>=28
    cp=sum(r['compact'] and r['split']=='reference' for r in pub)
    assert cp>=24
    layouts=read(P/'layout-index.json')
    for r in pub+obj:assert layouts[r['id']]['reserve']==224 and layouts[r['id']]['n']+224<=4096
    anchors=read(P/'score-anchors.json')
    assert len({r['source_prompt_sha256'] for r in anchors})==24
    for r in anchors:
        assert r['logit_index']+1==r['original_n']+len(r['append_ids'])<=4096
    cpu=read(E/'kl-cpu.json');assert [cpu['fixtures'][k]['initial_kl'] for k in ('dialogue','score')]==[0,0] and not cpu['initial_Cal_measured']
    b=pr['accounting'];pred=b['forecast']['scenario_seconds'];assert pred['reference_mean64_s']<pred['reference_mean96_s']<21600<pred['all_caps_s'] and b['hard_seconds']==21600
    return dict(status='STATIC_VERIFIED_AWAITING_MAIN_FREEZE',protocol_sha256=sha(V/'protocol.json'),pins_checked=len(pr['pins']),public_roots=725,program_sources=372,program_display_views=492,private_packets=2,items_per_packet=1217,reviewers_contacted=0,real_ballots=0,creative_cued_train_proposed=creative,reference_compact_proposed=cp,static_layouts=len(layouts),active_GPU_seconds=0,model_forwards=0,training_steps=0,api_calls=0,eligible_to_train=False,measured_Cal_initial_KL=None,source_checks=read(E/'objective.json')['verified_display_truth'],unchanged_original_gates=['REFERENCE','RANKING','REGRESSION','POOL'],pending=['main byte freeze and release of separate opaque packets','two fresh complete votes and reliability, per-split semantic quotas','real native targets, 24 dialogue replays and 24 frozen-Cal score anchor distributions','measured zero KL twice, gradients, memory, restore and admission forecast','unique fit and qualified scientific gates'])
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--record',action='store_true');args=parser.parse_args()
    result=verify()
    if args.record:save(E/'verification.json',result)
    else:assert result==read(E/'verification.json')
    print(result['status'],result['protocol_sha256'])
