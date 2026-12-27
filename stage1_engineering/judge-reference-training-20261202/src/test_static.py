import json,math,os,sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import *
from panel import *
from gate import *
from items import TRAIN,TEST
assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
sys.path.insert(0,str(REF/'src'))
import renderer as native
assert Path(native.__file__).resolve()==REF/'src/renderer.py'
from transformers import AutoTokenizer
tok=AutoTokenizer.from_pretrained(ENG/'judge-visibility-probe-20261129/assets/qwen',local_files_only=True,trust_remote_code=False)
assert 'torch' not in sys.modules
obj=read(E/'objective.json');pub=read(E/'open-intake.json')
assert set(TRAIN).isdisjoint(TEST) and len({r['id'] for r in obj})==len(obj)==492
assert Counter(r['split'] for r in obj)=={'train':240,'dev':12,'reference':96,'ranking':96,'familiar':48}
assert all(len(set(r)-{'id','question'})==0 for n,v in partitions(obj).items() if 'questions' in n for r in v)
for n,v in partitions(obj).items():assert read(E/(n+'.json'))==v
max_prompt=max_body=max_grade=0
for r in obj:
    q=r['question'];value,work=solve(q);assert value==r['gold']
    raw,mask,pos=native.reference_layout(tok,q);assert mask==[1]*len(raw) and pos==list(range(len(raw)))
    max_prompt=max(max_prompt,len(raw))
    if r['split'] in ('train','dev'):
        origin,t=accepted_trace(r,'Reference: wrong',True)
        assert origin=='program_verified' and target_ok(q,t) and not target_ok(q,'hallucinated derivation\nReference: '+value)
        assert accepted_trace(r,'Reference: '+value,False)[0]=='program_verified'
        assert accepted_trace(r,'Reference: '+value,True)[0]=='parent_Qwen_verified'
        ids=tok.encode(t,add_special_tokens=False)+[151645];max_body=max(max_body,len(ids))
        assert len(ids)<=128 and native.parse_reference(tok,t,True)==('value',value)
        assert tok.decode(ids[:-1],clean_up_tokenization_spaces=False)==t
        labels=[-100]*len(raw)+ids;assert labels[len(raw):]==ids and len(raw)+len(ids)<=4096
    if r['split']=='ranking':
        for v in r['candidates']:
            target='Recorded result: '+v+'.'
            assert native.scoring_layout(tok,q,target,'closed','R','OPEN')==native.scoring_layout(tok,q,target,'closed','D')
            x,_,_=native.scoring_layout(tok,q,target,'closed','R',value);max_grade=max(max_grade,len(x))
for split in ('reference','ranking','familiar'):
    rows=[r for r in obj if r['split']==split]
    for s in {r['source'] for r in rows}:
        u,v=[r for r in rows if r['source']==s]
        assert u['candidates']==v['candidates'] and u['slot']!=v['slot'] and u['gold']!=v['gold'] and len(u['gold'])==len(v['gold'])
    for f in {r['family'] for r in rows}:
        v=[r for r in rows if r['family']==f and r['variant']==0];assert sum(r['slot']==0 for r in v)==len(v)//2
assert len(pub)==len({r['id'] for r in pub})==len({r['source_group'] for r in pub})==725
lookup={uid:(t,turns) for bucket,uid,group,t,turns in public_catalogue() if uid in {r['id'] for r in pub}}
for r in pub:
    t,turns=lookup[r['id']];assert h(t)==r['prompt_sha256'] and r['turn_hashes']==list(map(h,turns))
    x,_,_=native.reference_layout(tok,t);max_prompt=max(max_prompt,len(x))
    assert native.parse_reference(tok,'Reference: OPEN',True)==('open','OPEN')
# Synthetic adjudication is a control-flow fixture only; never a real vote or eligible manifest.
votes={r['id']:dict(final='O2',veto=False,both_open=True,quantified_open_constraint=True) for r in pub}
o=select_open(pub,votes);assert {k:len(v) for k,v in o.items()}==PUBLIC_QUOTAS
blocks=schedule([r['id'] for r in obj if r['split']=='train'],o['train'],o['KL']);assert len(blocks)==80
for ep in (1,2):
    b=[r for r in blocks if r['epoch']==ep]
    for k,n in [('open',200),('objective',240)]:assert len({uid for r in b for uid in r[k]})==n
assert Counter(Counter(b['KL'] for b in blocks).values())=={3:16,4:8}
from review import agreement,public_result
assert agreement({'a':'O1','b':'H'},{'a':'O2','b':'C'})==(1.,1.) and agreement({'a':'O1'},{'a':'O1'})==(1.,None)
assert public_result(('O1',False),('H',False),('O1',False))['both_open'] is False
try:public_result(('C',False),('O2',False),('O2',False))
except ValueError:pass
else:raise AssertionError('ignored reviewer veto')
for r in pub:
    if r['split']=='reference' and r['stratum']=='multi':votes[r['id']]['both_open']=False
try:select_open(pub,votes)
except ValueError:pass
else:raise AssertionError('retained contested holdouts')
first=dict(objective_total=96,valid=92,both_truth_family=[7]*6,open_total=40,open=38,open_body_answers=0,familiar_sources=24,familiar_valid=46,familiar_both=21)
rank=dict(source_total=48,objective_total=96,valid=92,both_true=42,both_truth_family=[7]*6,open=12,open_total=12,both_rank=44,joint_family=[7]*6,score_instrument=True,paired={'parent_R':(6,0),'parent_D':(6,0)})
assert route('REFERENCE',metrics=first)=='RANKING' and route('REFERENCE',metrics=dict(first,open_body_answers=1))=='STOP_REFERENCE'
assert route('RANKING',metrics=rank)=='REGRESSION' and route('RANKING',metrics=dict(rank,paired={'parent_R':(5,0),'parent_D':(5,0)}))=='STOP_RANKING'
pubmet=dict(public_n=287,anchor_n=4,public_score_health=True,anchor_score_health=True,strict=232,short=65,near=49,long=146,anchor=4,cal_lo=-.0299,base_lo=.001,public_ref_valid=273,known_OPEN=32,anchor_ref_true=4)
assert public_ok(pubmet) and not public_ok(dict(pubmet,cal_lo=-.03)) and not public_ok(dict(pubmet,base_lo=0)) and not public_ok(dict(pubmet,known_OPEN=31))
pm=dict(groups=16,slots=112,score_health=True,min_per_group=6,open=16,legal=12,wide=8)
assert pool_ok(pm) and not pool_ok(dict(pm,wide=7)) and route('POOL',budget=False,metrics=pm)=='INCOMPLETE'
assert not fit_allowed(dict(review_complete=False)) and paired(0,0)==1.
assert set(sys.modules).isdisjoint({'torch','peft','vllm'})
print(serialize(dict(static_pass=True,objective_prompts=len(obj),public_prompt_hashes=len(lookup),ranking_OPEN_byte_equal_directions=192,largest_reference_input_tokens=max_prompt,largest_canonical_target_including_EOS=max_body,largest_new_R_grade_tokens=max_grade,fixture_only_schedule_steps=len(blocks),dual_reviews_received=0,scientific_gates_evaluated=0,gpu_seconds=0,model_forwards=0,fit_steps=0)))
