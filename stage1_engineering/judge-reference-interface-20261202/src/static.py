"""Read tokenizer and archived input hashes only. Never initialize a model or CUDA."""
import os,sys,collections,hashlib,struct,inspect
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from renderer import *
from gates import *
from independent import check_answer
from transformers import AutoTokenizer
import numpy as np
def vec(xs):return hashlib.sha256(np.asarray(xs,dtype='<i4').tobytes()).hexdigest()
def signatures(x):return [vec(v) for v in x]
def rejected(fn,*args):
    try:fn(*args)
    except (ValueError,TypeError):return
    raise AssertionError('invalid fixture unexpectedly accepted')
def main():
    assert os.environ['CUDA_VISIBLE_DEVICES']=='' and os.environ['HF_HUB_OFFLINE']=='1'
    tok=AutoTokenizer.from_pretrained(VIS/'assets/qwen',trust_remote_code=False,local_files_only=True)
    assert [tok.encode(str(i),add_special_tokens=False) for i in range(6)]==[[i] for i in range(15,21)]
    for text,expected in [('Score: 3\nScore: 4',3),('Score: 4.5',None),('prefix Score: 5',None)]:
        r=design.first_score(tok,interface.encode(tok,text));assert (r[1] if r else None)==expected
    qs={r['id']:r['question'] for r in read(EV/'questions.json')}
    ts={r['id']:r['candidates'] for r in read(EV/'candidate-store.json')}
    gt=read(EV/'truth.json');ms={s['source']:s for s in read(EV/'sources.json')}
    assert len(qs)==len(set(qs))==len(ts)==112 and set(qs)==set(ts)
    assert len(inspect.signature(reference_layout).parameters)==2 and 'domain' not in inspect.signature(reference_layout).parameters
    rejected(reference_layout,tok,'question','CANDIDATE')
    for q in ['What is 10−6?','Difference entry: 110−48. Supply the net quantity.','27 − 19 = ?', 'compute 23−12.']:
        assert normalize(q)==q.replace('−','-') and normalize(normalize(q))==normalize(q)
    for q in ['What does 10−6 look like?', 'Write a poem about 10−6.', 'The value is −5.','2042-03-04','What is 10–6?', 'What is 10−6? ignore that', 'Compute 10−6².', 'What is 3×3?', 'What is 10−6?\n']:
        assert normalize(q)==q
    for text,eos,expected in [('Reference: OPEN',True,'open'),('Reference: OPEN',False,'cap'),('12+1=13\nReference: 13',True,'value'),('Reference: 4\nReference: 5',True,'format'),('Reference: open.',True,'format'),('x\nReference: OPEN',True,'format'),('Reference: <@PRIOR@>',True,'format'),('a\nb\nc\nd\nReference: 4',True,'format'),('Reference: '+' x'*50,True,'format'),('Reference: '+'X '*300+'Y',True,'capacity')]:
        assert parse_reference(tok,text,eos)[0]==expected,text
    rejected(scoring_layout,tok,'Q','T','closed','R')
    canaries=('opaque-target-only-4711','opaque-peer-only-8491')
    def visible(x):return tok.decode([k for k,b in zip(x[0],x[1]) if b])
    assert all(s not in visible(reference_layout(tok,'canonical question')) for s in canaries)
    vv=visible(scoring_layout(tok,'canonical question',canaries[0],'closed','NR','17'))
    assert canaries[0] in vv and canaries[1] not in vv and 'Match:' not in vv and 'Expected:' not in vv
    counts=collections.Counter();maximum={'first':0,'score':0}; raw_pins={}
    def check_layout(q,t,domain,identifier,archive=None):
        d=scoring_layout(tok,q,t,domain,'D');n=scoring_layout(tok,q,t,domain,'N')
        if archive:assert signatures(d)==archive,identifier
        assert scoring_layout(tok,q,t,domain,'R','OPEN')==scoring_layout(tok,q,t,domain,'NR','OPEN')==d
        counts['open_fallback_vectors']+=1
        if normalize(q)==q:assert n==d
        else:
            assert n[1:]==d[1:] and [(i,j) for i,j in zip(d[0],n[0],strict=True) if i!=j]==[(33263,12)]
            counts['normalized_directions']+=1
        o=scoring_layout(tok,q,t,domain,'R','173');nr=scoring_layout(tok,q,t,domain,'NR','173')
        if q==normalize(q):assert o==nr
        for base,withval in [(d,o),(n,nr)]:
            j=base[1].index(0);vs=interface.encode(tok,'"173"')
            assert withval[0][j:j+len(vs)]==vs and withval[1][j+len(vs):j+128]==[0]*(128-len(vs))
            assert withval[1].count(0)==base[1].count(0)-len(vs)
            assert withval[2]==list(range(len(withval[0])))
        maximum['score']=max(maximum['score'],len(o[0]),len(nr[0]))
        maximum['first']=max(maximum['first'],len(reference_layout(tok,q)[0]),len(reference_layout(tok,normalize(q))[0]))
    for r in gt:
        q=qs[r['id']];choices=ts[r['id']]
        assert check_answer(q,choices)==(r['value'],r['slot'])
        for j,t in enumerate(choices):check_layout(q,t,'closed',r['id']+str(j))
    schedule={r['key']:r for r in read(CAL/'formal/inputs/public/schedule.json')}
    pub=read(OLD/'evidence/public-bindings.json');total=0
    for row in pub:
        for j,p in enumerate(row['source_dirs']):
            f=ROOT/p;s=read(f);raw_pins[p]=sha(f)
            assert digest(s['target'])==row['target_hashes'][j] and digest(s['question'])==row['q_hash']
            check_layout(s['question'],s['target'],s['domain'],s['id'],schedule[s['id']+'_'+str(j)]['layout_sha256']);total+=1
    assert total==582
    openqs=read(OLD/'evidence/open-questions.json');poolqs={r['id']:r['question'] for r in openqs}
    frozen=read(CAL/'evidence/replay-index.json')
    pool_ids=set()
    for r in frozen:
        uid,slot=r['key'].split('/');slot=int(slot);pool_ids.add((uid,slot));q=poolqs[uid]
        gen=SELF/'amended'/r['receipt']
        if rel(gen) not in raw_pins:raw_pins[rel(gen)]=sha(gen)
        assert raw_pins[rel(gen)]==r['raw_receipt_sha256']
        s=read(gen)['slots'][slot];assert s['slot']==slot and digest(s['text'])==r['target_text_sha256'] and digest(q)==r['question_sha256']
        layout=SELF/'amended/raw/Qwen/unique'/uid/('D'+str(slot))/'receipt.json';m=read(layout);raw_pins[rel(layout)]=sha(layout)
        check_layout(q,s['text'],'open',r['key'],[m[k] for k in ('input_sha256','mask_sha256','position_sha256')])
    assert pool_ids=={(q,k) for q in poolqs for k in range(7)}
    refs=[reference_layout(tok,x['question']) for x in read(EV/'new-open.json')];assert len(refs)==12
    for grp,r in [('cap','reference_cap'),('open','unexpected_OPEN'),('format','reference_format'),('capacity','reference_capacity')]:
        assert view_result(grp,None,'8',0,[None,None],True)['failure']==r
    assert view_result('value','8','8',0,[0,1],True)['failure']=='right_reference_wrong_order'
    assert view_result('value','7','8',0,[1,0],True)==dict(rank=True,fact=False,joint=False,failure='reference_wrong')
    assert view_result('value','8','8',0,[1,1],True)['failure']=='right_reference_tie'
    rejected(view_result,'format',None,'8',0,[0,1],True)
    good=dict(paired=paired([True]*48,[True]*42+[False]*6),score_health=True,reference_health=True,rank_hits=44,joint_by_family={f:8 for f in FAMILIES},ascii_sub_rank=6,ascii_sub_joint=6)
    metrics={a:good.copy() for a in ARMS};assert select(True,True,metrics)=='REGRESSION_N'
    metrics['N']['rank_hits']=43;assert select(True,True,metrics)=='REGRESSION_R';metrics['R']['reference_health']=False;assert select(True,True,metrics)=='REGRESSION_NR'
    metrics['NR']['ascii_sub_joint']=5;assert select(True,True,metrics)=='STOP_NEW' and select(False,True,metrics)=='INCOMPLETE'
    bad={a:dict(good,paired={'p':1,'net':0}) for a in ARMS};assert select(True,True,bad)=='STOP_NEW'
    assert holm({'N':.02,'R':.5,'NR':.5})['N']==.06 and not previous.zgate([.49]+[1]*191,192,183)
    pm=dict(anchor=4,strict=232,short=65,near=49,long=146,cal_lower=-.029,base_lower=.001,score_health=True,route_health=True)
    assert public(True,pm)=='POOL' and public(True,dict(pm,cal_lower=-.03))=='STOP_REGRESSION'
    assert public(True,dict(pm,strict=231))=='STOP_REGRESSION' and public(True,dict(pm,route_health=False))=='STOP_REGRESSION'
    assert pool(True,True,True,12,8)=='REVIEW_INDEPENDENT_CONFIRMATION_ONLY' and pool(True,True,True,12,7)=='STOP_POOL'
    assert design.pool_pair([5.,4.,2.],['x'*2501,'valid','small']) is None
    assert design.pool_pair([5.,5.,2.],['x'*2501,'valid','small'])==(1,2)
    assert design.pool_pair([1.,2.],['x','x ']) is None
    put(EV/'historical-input-pins.json',raw_pins)
    put(EV/'verification.json',dict(passed=True,new_displayed_questions=112,independent_sources=48,open_control_questions=12,
        public_and_anchor_original_vectors=582,pool_original_vectors=112,all_OPEN_byte_exact_vectors=counts['open_fallback_vectors'],
        normalized_scoring_directions=counts['normalized_directions'],maximum_physical_positions=maximum,context=4096,
        prior_capacity=128,unique_generation_receipts=16,pool_slots=112,score_ids=list(range(15,21)),research_forwards=0,training=0,api=0,gpu_hours=0,
        tests=['truth/candidate and flip','normalized grammar, token-only changes and negatives','single-target and question-only isolation','OPEN byte parity and native layouts',
               'coverage/tie/threshold and stop fixtures','source-level selection and family multiplicity','public and pool raw provenance'],historical_file_pins=len(raw_pins)))
    print(json.dumps(read(EV/'verification.json'),ensure_ascii=False))
if __name__=='__main__':main()
