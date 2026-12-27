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
    check('independent sources & questions',len({x['source_id'] for x in items})==len({x['question_sha'] for x in items})==64)
    proof2=rd(OUT/'checks/isolation.json')
    check('schedule and actual 64-step history',proof2['steps']==1277 and proof2['stream_terms_first64']=={'human':476,'program':50,'open_kl':22,'program_kl':10,'dialogue':32})
    check('6 exclusion sets and 4 identity dimensions',len(proof2['overlap'])==6 and all(len(d)==4 and not any(d.values()) for d in proof2['overlap'].values()))
    check('cache, layouts and teacher assets',rd(OUT/'checks/cache.json')['counts']=={'program':2304,'human':9546} and len(rd(OUT/'inputs/teacher-manifest.json'))==168 and len(rd(OUT/'inputs/live-index.json'))==128)
    check('no labels in live input index',all(set(z)=={'input','input_sha','layout','physical'} for z in rd(OUT/'inputs/live-index.json').values()))
    check('inherited marker syntax inline/line start',all(marks(s) for s in ['Compare.\nScore A: 5\nScore B: 0','a. Score A:3; Score B:\t4!']))
    check('duplicate/missing/reversed/non-integer/out-of-range rejected',not any(marks(s) for s in [
        'Score A: 1','Score B: 5\nScore A: 0','Score A: 1 Score A: 4 Score B: 1','Score A: 2.5 Score B: 4',
        'Score A: 55 Score B: 4','Score A: 3 Score B: 6','Score A: 4 Score B:']))
    ids=pp.encode('Okay.\nScore A: 3\nScore B: 2')
    ids=[pp.encode('!')[0]]*(224-len(ids))+ids
    pos=pp.read_marks(ids)
    tape=dict(ids=ids,coords={'at':list(pos),'body':210},stop='CAP',values=[{'u3':3.12,'Z':.92},{'u3':2.31,'Z':1.}])
    check('224 cap valid if both natural marks present',decoded(tape,lambda ids:'text')['digits']==[3,2])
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
    check('stratified all-view selection',proof['selected']==dict(human=32,short=8,natural_cot=8,dual_front=8,dual_back=8) and proof['pool_before_exclusions']==1152+4773)
    check('inactive views retained',proof2['program_selected_status']==dict(active=11,masked=21) and proof2['independent_draw_identical'])
    check('live NPZ bindings',rd(OUT/'checks/cache.json')['inputs_rebuilt_from_NPZ']==128)
    cases={s+str(i):s for s in DOMAINS for i in range(32)}
    ref=dict.fromkeys(cases,0)
    truth={k:dict(gold='Blue',foil='Rose') for k,d in cases.items() if d=='program'}
    def item(a,b):
        return dict(tokens=50,body=[5]*8,text='Notes.',digits=[a,b],u=[float(a),float(b)],Z=[.99,.99],stop='EOS')
    def state(p,h):
        rows={}
        for domain,count in [('program',p),('human',h)]:
            for i in range(32):
                k=domain+str(i)
                rows[k+'/AB']=item(4,1)
                rows[k+'/BA']=item(1,4) if i<count else item(3,2)
        return rows
    def run(y,x=None):return decision(cases,ref,truth,state(16,16) if x is None else x,y)
    def good():return state(16,19)
    def bad(d,k):return k in d['reasons'] and not d['passed'] and d['route']=='STOP_D0_ZERO_FIT'
    def reverse(tab,k):
        tab[k+'/AB']=item(3,2);tab[k+'/BA']=item(5,1)
    def two_wrong(t,k):
        t[k+'/AB']=item(1,4);t[k+'/BA']=item(4,1)
    res=run(good())
    check('strict gain +3 passes',res['passed'] and res['route']=='ALLOW_ONE_FRESH_FIT')
    check('strict gain +2 insufficient',bad(run(state(16,18)),'same_all'))
    check('no previous per-domain floor',run(state(14,21))['passed'])
    check('same is not synonymous with correct',classify([5,0],[0,5],1)['both_wrong'])
    z=good();two_wrong(z,'program0')
    check('joint both-wrong +1',run(z)['passed'])
    two_wrong(z,'human0')
    check('joint both-wrong +2',bad(run(z),'both_wrong'))
    for delta in [0,-1]:
        t=deepcopy(res['stats']);t['human']['both_correct_delta']=delta
        check('explicit both-correct threshold '+str(delta),gates(res['before'],res['after'],t,32)['both_correct']==(delta==0))
    for dom in DOMAINS:
        for gain,loss,pass_it in [(0,1,True),(0,2,False),(1,2,True),(3,3,False)]:
            a=state(16,16);b=good()
            for i in range(gain):reverse(a,dom+str(i+20))
            for i in range(loss):reverse(b,dom+str(i+26))
            r=run(b,a);stats=r['stats'][dom]
            check(dom+' gains/losses %d/%d'%(gain,loss),r['passed']==pass_it and stats['gain']==gain and stats['loss']==loss and r['checks'][dom+'_net']==(gain>=loss-1) and r['checks'][dom+'_loss']==(loss<=2))
        x=good();x[dom+'22/BA']=item(4,1);s=run(x)['stats'][dom]
        check(dom+' correct-to-tie loss',s['loss']==s['correct_to_tie']==1)
        for tied in [9,10]:
            x=good()
            for i in range(tied):x[dom+str(i)+'/AB']['digits']=[4,4]
            check(dom+' equal digit orders '+str(tied),run(x)['passed']==(tied==9))
        for d in [-1281,-1280,512,513]:
            x=good();base,extra=divmod(d,64)
            for i,k in enumerate(k for k in x if k.startswith(dom)):x[k]['tokens']+=base+(i<extra)
            check(dom+' total length delta '+str(d),run(x)['passed']==(-1280<=d<=512))
        for post in (False,True):
            x=state(16,16);y=good();q=(y if post else x)[dom+'0/BA'];s=dom+str(post)
            q['Z']=[1.,.90];check(s+' exact 0.90 passes',run(y,x)['passed'])
            q['Z']=[1.,np.nextafter(.90,0.)];check(s+' subthreshold mass',bad(run(y,x),'Z'))
            q['Z']=[1.,.91];q['text']='   '
            check(s+' whitespace-only',bad(run(y,x),'nonempty'))
            q['digits']=q['u']=q['Z']=None
            check(s+' absent mark valid receipt stops',bad(run(y,x),'valid'))
    for n in [2,3]:
        x=good()
        for i in range(n):x['program'+str(i)+'/AB']['text']='Both responses are correct.'
        r=run(x)
        check('program compatibility loss '+str(n),r['stats']['program']['compatible_delta']==-n and r['checks']['program_compatible']==(n==2) and r['passed']==(n==2))
    tr=truth['program0']
    for i,(slot,vals) in enumerate([('AB','Answer A is incorrect.'),('BA','Answer A is correct.'),('BA','The correct answer is Rose.'),('AB','Blue is wrong.')]):
        x=good();x['program0/'+slot]['text']=vals
        check('truth and slot remapping '+str(i),not run(x)['pairs']['program0']['after']['text_pass'])
    a=item(1,4);b=item(1,4)
    check('inverted discrete and nonpositive T3 independently veto',set(compatibility(a,b,0,tr)['vetoes'])=={'AB/inverted_digit','nonpositive_signed_delta'})
    a['digits']=[4,4];b['digits']=[4,4]
    check('both equal can still fail signed margin',compatibility(a,b,0,tr)['vetoes']==['nonpositive_signed_delta'])
    x=good()
    for v in x.values():v['body']=[9]*8
    rr=run(x)
    check('128 major edits never gate',rr['passed'] and all(t['report_gt_half']==64 for t in rr['stats'].values()) and edit([1,2],[2,2])==.5)
    x.pop('human0/AB');check('missing direction fails closed',err(lambda:run(x)))
    x=good();x['human0/AB']['u'][0]=float('nan');check('reject non-finite receipt',err(lambda:run(x)))
    x=good();x['human0/AB']['tokens']=225;check('over cap is malformed',err(lambda:run(x)))
    check('16+16 not admissible',err(lambda:decision({k:d for k,d in cases.items() if int(k[len(d):])<16},ref,truth,good(),good())))
    d=rd(OUT/'checks/old-disclosure.json')
    check('historical replay is disclosure only',d['route']=='DISCLOSURE_ONLY_NOT_ADMISSION' and 'passed' not in d and d['old_result']=='STOP_D0_ZERO_FIT' and d['ordinary_eligibility_crosschecks']==32)
    check('explicit historical reconciliation',[(t['gain'],t['loss']) for t in d['stats'].values()]==[(1,1)]*2 and [sum(t[k+'_delta'] for t in d['stats'].values()) for k in ['same','both_correct','both_wrong']]==[4,3,1])
    p=rd(OUT/'checks/power.json')
    check('simulation matched scalar reducer',p['old_input_sha']==digest(OUT/'checks/old-disclosure.json') and all(v['scalar_cross_checks']==1000 and v['N']==200000 and v['counts']['joint']==v['counts']['through_compatible'] for v in p['results'].values()))
    seal('checks/tests.json',dict(passed=len(passed),failed=0,checks=passed,cpu_only=True,model_runs=0,old_stop_preserved=True))
    print('CPU CHECKS',len(passed),'PASS')
if __name__=='__main__':rule()
