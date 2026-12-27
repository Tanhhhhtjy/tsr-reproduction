"""Only artificial margins and short parser strings. Never infer or inspect any witness scores."""
from common import *
from gate import *
from choose import select
import sys, random, numpy as np
sys.path.insert(0,str(E/'judge-pairwise-probe-20261209/src'))
import pairprobe as pp
from copy import deepcopy
passed=[]
def check(desc,ok):
    must(ok,desc);passed.append(desc)
def err(f):
    try:f()
    except (ValueError,KeyError,TypeError):return True
    return False
def marks(text,eos=True):
    ids=pp.encode(text)+([151645] if eos else [])
    return pp.read_marks(ids)
def rule():
    items,labels,proof=select()
    check('immutable redraw',items==rd(OUT/'inputs/sample.json') and labels==rd(OUT/'private/targets.json'))
    check('independent sources & questions',len({x['source_id'] for x in items})==len({x['question_sha'] for x in items})==32)
    proof2=rd(OUT/'checks/isolation.json')
    check('schedule and actual 64-step history',proof2['steps']==1277 and proof2['stream_terms_first64']=={'human':476,'program':50,'open_kl':22,'program_kl':10,'dialogue':32})
    check('9 exclusion sets and 4 identity dimensions',len(proof2['overlap'])==9 and all(len(d)==4 and not any(d.values()) for d in proof2['overlap'].values()))
    check('cache, layouts and teacher assets',rd(OUT/'checks/cache.json')['counts']=={'program':2304,'human':9546} and len(rd(OUT/'inputs/teacher-manifest.json'))==168 and len(rd(OUT/'inputs/live-index.json'))==64)
    check('no labels in live input index',all(set(z)=={'input','input_sha','layout','physical'} for z in rd(OUT/'inputs/live-index.json').values()))
    check('inherited marker syntax inline/line start',all(marks(s) for s in ['Compare.\nScore A: 5\nScore B: 0','a. Score A:3; Score B:\t4!']))
    check('duplicate/missing/reversed/non-integer/out-of-range rejected',not any(marks(s) for s in [
        'Score A: 1','Score B: 5\nScore A: 0','Score A: 1 Score A: 4 Score B: 1','Score A: 2.5 Score B: 4',
        'Score A: 55 Score B: 4','Score A: 3 Score B: 6','Score A: 4 Score B:']))
    ids=pp.encode('Okay.\nScore A: 3\nScore B: 2')
    ids=[pp.encode('!')[0]]*(224-len(ids))+ids
    pos=pp.read_marks(ids)
    tape=dict(ids=ids,coords={'at':list(pos),'body':210},stop='CAP',values=[{'u3':3.12},{'u3':2.31}])
    check('224 cap valid if both natural marks present',decoded(tape)['digits']==[3,2])
    check('cap not padded or truncated by gate',err(lambda:decoded(dict(tape,ids=ids[:-1]))) and err(lambda:decoded(dict(tape,ids=ids+[1]))))
    check('EOS counted in length',decoded(dict(tape,stop='EOS',ids=ids[:-1]+[151645],coords=None,values=None))['tokens']==224)
    row=np.full(152064,-40.);row[15:21]=np.arange(6)
    val,_=pp.read_row(row,20,3)
    check('T3 native six-way expectation',abs(val-np.average(np.arange(6),weights=np.exp(np.arange(6)/3)))<1e-13 and val!=pp.read_row(row,20,1)[0])
    check('physical BA sign inversion',classify([4,1],[2,3],0)['delta']==2 and classify([4,1],[2,3],0)['same'])
    check('canonical second winner honored',classify([1,4],[4,1],1)['correct'] and not classify([1,4],[4,1],0)['correct'])
    check('strict reverse is not same',not classify([4,1],[4,2],0)['same'] and classify([4,1],[4,2],0)['correct'])
    check('order tie not same; zero debiased margin never correct',not classify([1,1],[0,3],0)['same'] and not any(classify([2,0],[2,0],w)['correct'] for w in (0,1)))
    check('no epsilon',classify([2+1e-13,2],[0,0],0)['correct'])
    cases={s+str(i):s for s in DOMAINS for i in range(16)}
    ref=dict.fromkeys(cases,0)
    def item(a,b):
        return dict(tokens=50,body=[5]*30,digits=[a,b],u=[float(a),float(b)],stop='EOS')
    def state(sames):
        return {k+'/'+o:item(4,1) if o=='AB' else (item(1,4) if int(k[len(kind):])<sames[kind] else item(3,2))
             for k,kind in cases.items() for o in ORDERS}
    def test(before,after):return decision(cases,ref,before,after)
    old=state(dict.fromkeys(DOMAINS,10)); now=state(dict.fromkeys(DOMAINS,11))
    check('overall +2 exactly passes',test(old,now)['passed'])
    check('overall +1 alone stops',test(old,state(dict(program=10,human=11)))['reasons']==['same_all'])
    check('sector -1 exactly passes',test(old,state(dict(program=9,human=13)))['passed'])
    check('sector -2 despite total +2 stops',test(old,state(dict(program=14,human=8)))['reasons']==['human_same'])
    check('both orders can agree and be jointly wrong',classify([2,3],[3,2],0)['same'] and not classify([2,3],[3,2],0)['correct'])
    def wrong(tab,k):
        tab[k+'/AB']=item(0,4);tab[k+'/BA']=item(4,0)
    x=deepcopy(now); y=deepcopy(old)
    wrong(x,'program0')
    check('loss 1 and gain 0 fails',test(y,x)['reasons']==['program_gain'])
    wrong(y,'human1')
    check('human gains cannot rescue program losses',test(y,x)['reasons']==['program_gain'])
    wrong(y,'program1')
    check('gain=loss=1 accepted',test(y,x)['passed'] and test(y,x)['stats']['program']['loss']==1)
    wrong(y,'program2');wrong(x,'program3')
    check('gain=loss=2 rejected',test(y,x)['reasons']==['program_loss'])
    x=deepcopy(now);x['human1/AB']=item(3,2);x['human1/BA']=item(3,2)
    check('exact tie after correct counts as loss',test(old,x)['stats']['human']['loss']==1)
    check('tie to correct counts as gain',test(x,now)['stats']['human']['gain']==1)
    x=deepcopy(now)
    for k in list(x)[:9]:x[k]['digits']=[4,4]
    check('9/64 tied digits pass independently of strict utility',test(old,x)['passed'])
    x[list(x)[9]]['digits']=[5,5]
    check('10/64 equal digits fail',test(old,x)['reasons']==['post_equal_digits'])
    check('pre-update equal digits descriptive only',test(dict(old,**{k:dict(v,digits=[4,4]) for k,v in old.items()}),now)['passed'])
    x=deepcopy(now)
    for k in x:
        if k.startswith('human'):x[k]['tokens']+=8
        else:x[k]['tokens']-=8
    check('per-domain plus 256 tokens passes',test(old,x)['passed'])
    x['human0/BA']['tokens']+=1
    check('per-domain plus 257 fails even with offset',test(old,x)['reasons']==['human_length'])
    x=deepcopy(now)
    for k in x:x[k]['body']=[6]*30
    d=test(old,x)
    check('100% text replacement never gates',d['passed'] and d['stats']['program']['report_gt_half']==32)
    check('edit definition strict >.5',edit([1,1],[1,2])==.5 and edit([1],[2,3])==1)
    for table in (old,now):
        x=deepcopy(table);x['program8/AB'].update(digits=None,u=None,body=None)
        check('invalid natural order stops '+('pre' if table is old else 'post'),test(x,now)['route']=='STOP_D0_ZERO_FIT' if table is old else test(old,x)['route']=='STOP_D0_ZERO_FIT')
    x=deepcopy(now);x.pop('human4/BA')
    check('partial technical package cannot route',err(lambda:test(old,x)))
    x=deepcopy(now);x['human4/BA']['u'][0]=float('nan')
    check('non-finite technical row rejected',err(lambda:test(old,x)))
    # Randomized cross-check using an independent mapping back to identity and signs.
    rng=random.Random(20261213)
    for _ in range(100):
        ref={k:rng.randrange(2) for k in cases}
        tabs=[{k+'/'+o:item(rng.randrange(6),rng.randrange(6)) for k in cases for o in ORDERS} for _ in range(2)]
        got=test(*tabs)
        pair_stats={}
        for dom in DOMAINS:
            changes=Counter()
            for k in cases:
                if cases[k]!=dom:continue
                passed_prev=[]
                for j,d in enumerate(tabs):
                    l=d[k+'/AB']['u']; r=d[k+'/BA']['u'][::-1]
                    correct=(l[ref[k]]+r[ref[k]]>l[1-ref[k]]+r[1-ref[k]])
                    passed_prev.append(correct)
                    changes['same'+str(j)]+=int((l[0]>l[1] and r[0]>r[1]) or (l[1]>l[0] and r[1]>r[0]))
                changes['loss']+=int(passed_prev==[True,False]);changes['gain']+=int(passed_prev==[False,True])
            expected=got['stats'][dom]
            must([expected[k] for k in ('gain','loss','same_before','same_after')]==[changes[k] for k in ['gain','loss','same0','same1']])
            pair_stats[dom]=changes
        must(got['passed']==(sum(r['same1']-r['same0'] for r in pair_stats.values())>=2 and all(
            r['loss']<=min(1,r['gain']) and r['same1']+1>=r['same0'] for r in pair_stats.values()) and
            sum(t['digits'][0]==t['digits'][1] for t in tabs[1].values())<=9))
    check('independent 100 synthetic packages, both target slots',True)
if __name__=='__main__':
    rule();seal('checks/tests.json',dict(passed=len(passed),failed=0,names=passed,device='CPU',model_calls=0,no_new_generation=True))
    print(len(passed),'CPU fixtures passed')

