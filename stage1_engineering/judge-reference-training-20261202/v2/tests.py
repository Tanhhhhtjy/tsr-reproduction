"""Static counterexamples use synthetic outputs only. No human votes or scientific passes."""
from pathlib import Path
import json
from math import isclose
from reference_v2 import CAP,EOS,OPEN,read_reference,open_body_other,parent_key
from supervision import proofs,select_target,provenance
from solve import solve
from gate import route,PUBLIC_QUOTAS
from budget import estimate,admits

def run(tok):
    root=Path(__file__).resolve().parents[1]
    previous=json.loads((root/'protocol-draft.json').read_bytes())
    inventory=json.loads((root/'evidence/objective.json').read_bytes())
    tests=[]
    def check(label,condition):
        if not condition:raise AssertionError(label)
        tests.append(label)
    def reject(label,fn):
        try:fn()
        except ValueError:check(label,True)
        else:raise AssertionError(label)
    def enc(text,eos=EOS[0]):
        return tok.encode(text,add_special_tokens=False)+[eos]
    def parse(text):
        return read_reference(tok,enc(text))
    for n in (0,1,3,4,9,10,11):
        s='x = 1\n\n'*n+'Reference: 1'
        check('objective/work/'+str(n),parse(s).status==('value' if n<=10 else 'format'))
    check('objective/whitespace-blank',parse('a\n \t\n\nReference: 7\n\n').work==('a',))
    check('objective/verbatim',parse('Reference: +007').value=='+007')
    check('objective/duplicate',parse('Reference: 0\n\nReference: 7').reason=='field_count')
    check('objective/duplicate-case',parse('reference: 0\nReference: 7').reason=='field_count')
    for i,malformed in enumerate(['Reference:','Reference: ','Reference:7','Reference:  7','REFERENCE: 7','Reference: 7 ','Reference: 7\ncomment','Reference: <7>','Reference: 7\x00']):
        check('objective/malformed/'+str(i),parse(malformed).status=='format')
    check('score/slot128-stays',parse('Reference: v'+' q'*145).status=='capacity')
    for i,s in enumerate(['\n'+OPEN,OPEN+'\n',OPEN+' ',OPEN+'.','reference: open', 'x\n\n'+OPEN,OPEN+'\ncomment','Reference: Open','Reference: OPEN because several answers work', OPEN+'\n'+OPEN]):
        check('strict-open/reject/'+str(i),parse(s).status=='format')
    key=lambda s,m,stage,repeat,q:parent_key(s*64,m*64,stage,repeat,q)
    basekey=key('a','b','REFERENCE',False,'q')
    check('cache/pins-and-order',len({basekey,key('c','b','REFERENCE',False,'q'),key('a','c','REFERENCE',False,'q'),key('a','b','D0',False,'q'),key('a','b','REFERENCE',True,'q'),key('a','b','REFERENCE',False,'q2')})==6)
    for eos in EOS:
        check('open/native/'+str(eos),read_reference(tok,enc(OPEN,eos)).status=='open')
    for text,body in [(OPEN,False),(OPEN+'\n',False),('Reference: open!',False),('work\n'+OPEN,True),(OPEN+'\nwork',True),('Reference: 7',True),('',True)]:
        check('open/body-other/'+repr(text),open_body_other(tok,enc(text))==body)
    tail=enc('\nReference: 7')
    x=tok.encode('x',add_special_tokens=False);assert len(x)==1
    edge=x*(CAP-len(tail))+tail
    check('limit/224-with-EOS',read_reference(tok,edge).status=='value')
    check('limit/224-without-EOS',read_reference(tok,x*CAP).status=='cap' and open_body_other(tok,x*CAP))
    reject('limit/short-unfinished',lambda:read_reference(tok,edge[1:-1]))
    reject('limit/225',lambda:read_reference(tok,x+edge))
    reject('limit/interior-EOS',lambda:read_reference(tok,[EOS[0]]+edge[1:]))
    check('limit/unassigned',read_reference(tok,[152063]+tail).reason=='unassigned_token')
    toy=dict(split='train',family='product',question='Give the product of 8 and 10.',gold='80')
    steps=[f'{i*8} + 8 = {(i+1)*8}' for i in range(10)]
    kept=enc('\n\n'.join(steps)+'\n\nReference: 80',EOS[1])
    target=select_target(tok,toy,kept)
    check('train/keep-ten-verbatim',target.origin=='self_work' and target.work_lines==10 and list(target.native_ids)==kept)
    for name,s,why in [('wrong-step','8 + 8 = 17\nReference: 80','unverified_work'),
                       ('irrelevant','99 + 2 = 101\nReference: 80','unverified_work'),
                       ('prose','This looks likely.\nReference: 80','unverified_work'),
                       ('wrong-final','Reference: 81','incorrect_final'),
                       ('duplicate','Reference: 81\nReference: 80','field_count')]:
        fallback=select_target(tok,toy,enc(s))
        check('train/fallback/'+name,fallback.origin=='program_work' and fallback.reason==why and parse(tok.decode(list(fallback.native_ids[:-1]))).value=='80')
    check('train/self-final-only',select_target(tok,toy,enc('Reference: 80')).origin=='self_final_only')
    check('train/capped-raw-preserved',select_target(tok,toy,x*224).reason=='no_native_EOS')
    reject('train/incomplete-technical',lambda:select_target(tok,toy,x*50))
    reject('train/no-eval-supervision',lambda:select_target(tok,dict(toy,split='ranking'),kept))
    reject('train/independent-gold',lambda:select_target(tok,dict(toy,gold='81'),kept))
    cases=[r for r in inventory if r['split']=='train']
    nproof=0
    for row in cases:
        value,_=solve(row['question']);assert value==row['gold']
        for tr in proofs(row['question'],row['family']):
            raw=enc('\n\n'.join(tr)+'\nReference: '+value)
            assert select_target(tok,row,raw).native_ids==tuple(raw)
            nproof+=1
    check('train/all-six-families-verified-certificates',nproof>=len(cases))
    q=dict(split='train',family='sum',question='What is the combined count of 42 and 16?',gold='58')
    raw=enc('Step 1: 42 + 6 = 48\n\nStep 2: 48 + 10 = 58\n\nReference: 58')
    check('train/grounded-equations',select_target(tok,q,raw).origin=='self_work')
    raw=enc('42 - 6 = 36\n42 + 16 = 58\nReference: 58')
    check('train/disconnected-equation',select_target(tok,q,raw).origin=='program_work')
    fakes={r['id']:enc('Reference: '+r['gold']) if i%3==0 else enc('wrong') for i,r in enumerate(cases)}
    audit=provenance(cases,fakes,tok)
    check('train/provenance-full-denom',audit['groups']['all']['native_yield_denominator']==240 and audit['groups']['all']['self_final_only']==80 and audit['groups']['all']['program_work']==160 and len(audit['details'])==240)
    reject('train/missing-attempt',lambda:provenance(cases,{},tok))
    fit=dict(review_complete=True,arbitrated=True,raw_agreement=.85,kappa=.70,source_reconstruction_ok=True,dedup_ok=True,safety_ok=True,per_stratum_ok=True,audited_objective=492,audited_public=725,open_selected=PUBLIC_QUOTAS,train_closed_verified=240,all_complete_targets_native_EOS=True,replay_valid=24,new_KL_only=True,initial_full_KL_zero=True,smoke_restore_ok=True)
    first=dict(valid=92,objective_total=96,both_truth_family=[7]*6,open_total=40,open=38,open_body_answers=0,familiar_sources=24,familiar_valid=46,familiar_both=21)
    rank=dict(first,open=12,open_total=12,source_total=48,both_rank=44,joint_family=[7]*6,score_instrument=True,paired={'parent_R':(6,0),'parent_D':(6,0)})
    public=dict(public_n=287,anchor_n=4,public_score_health=True,anchor_score_health=True,strict=232,short=65,near=49,long=146,anchor=4,cal_lo=-.0299,base_lo=.0001,public_ref_valid=273,known_OPEN=32,anchor_ref_true=4)
    pool=dict(groups=16,slots=112,score_health=True,min_per_group=6,open=16,legal=12,wide=8)
    for stage,m,go,changes in [
        ('D0',fit,'ONE_FIT',dict(kappa=.699,raw_agreement=.849,initial_full_KL_zero=False,review_complete=False)),
        ('REFERENCE',first,'RANKING',dict(open_body_answers=1,open=37,valid=91)),
        ('RANKING',rank,'REGRESSION',dict(both_rank=43,score_instrument=False,paired={'parent_R':(5,0),'parent_D':(5,0)})),
        ('REGRESSION',public,'POOL',dict(anchor=3,cal_lo=-.03,base_lo=0,known_OPEN=31,long=145)),
        ('POOL',pool,'REVIEW_INDEPENDENT_CONFIRMATION_ONLY',dict(wide=7,legal=11,open=15))]:
        check('route/'+stage+'/advance',route(stage,metrics=m)==go)
        for k,v in changes.items():
            check('route/'+stage+'/'+k,route(stage,metrics=dict(m,**{k:v}))=='STOP_'+stage)
        check('route/'+stage+'/incomplete',route(stage,complete=False)=='INCOMPLETE' and route(stage,budget=False)=='INCOMPLETE')
    a=previous['accounting'];b=estimate(a);r=a['historical_sec_per_ref_token']
    fixed=1500+80*a['historical_fit_sec_per_step']
    check('cost/ref-grade-replay', (b['ref_requests'],b['score_requests'],b['dialogue_KL_requests'])==(1174,1353,24))
    check('cost/worst-independent',isclose(b['all_caps_s'],(1174*224+24*128+1353*10)*r+fixed))
    check('cost/release',admits(11000,10500,40) and not admits(11000,10500,41) and not admits(0,b['all_caps_s'],0))
    check('cost/historical-no-new-measurement',isclose(b['historical_length_scenario_s'],a['typical_all_stages_s']))
    reject('cost/bad-estimate',lambda:admits(0,float('nan'),1))
    return dict(static_cases=len(tests),passed=tests,training_certificate_fixtures=nproof,accounting=b,
                fixture_only=True,review_labels_generated=0,model_forwards=0,training_steps=0,api=0,gpu_seconds=0)
