from common import *
from dgstats import *
from copy import deepcopy
from collections import Counter
def main():
    tests=[]
    def test(t,ok):must(ok,t);tests.append(t)
    ids={q+str(i):q for q in DOMAINS for i in range(32)}
    targets=dict.fromkeys(ids,0)
    truth={k:dict(gold="Blue",foil="Rose") for k,d in ids.items() if d=='program'}
    def row(a,b):
        return dict(tokens=50,body=[5],text='Notes.',digits=[a,b],u=[float(a),float(b)],Z=[.99,.99],stop='EOS')
    def state(p,h):
        tab={}
        for kind,n in zip(DOMAINS,(p,h)):
            for j in range(32):
                key=kind+str(j)
                tab[key+'/AB']=row(4,1);tab[key+'/BA']=row(1,4) if j<n else row(3,2)
        return tab
    def check(y,stage='preflight',before=None):
        return reduce_live(ids,targets,truth,state(16,16) if before is None else before,y,stage)
    def end(y):return check(y,'endpoint')
    test('unchanged preflight allowed',check(state(16,16))['passed'])
    test('endpoint unchanged insufficient',end(state(16,16))['reasons']==['strict_same'])
    test('pooled +3 exact',end(state(13,22))['passed'])
    test('pooled +2 fails',not end(state(16,18))['passed'])
    for domain in DOMAINS:
        for z in [0.9,0.89999999]:
            for step in ('before','after'):
                a=state(16,16);b=state(16,16)
                (a if step=='before' else b)[domain+'6/BA']['Z']=[z,1]
                test(f'{domain} {step} Z {z}',check(b,before=a)['passed']==(z>=.9) and health(one_phase(ids,a if step=='before' else b))==(z>=.9))
        for dl in (-1281,-1280,512,513):
            a=state(16,16)
            q,r=divmod(dl,64)
            for i,k in enumerate(k for k in a if k.startswith(domain)):a[k]['tokens']+=q+int(i<r)
            test(f'{domain} tokens {dl}',check(a)['passed']==(-1280<=dl<=512))
        for n in (9,10):
            a=state(16,19)
            for i in range(n):a[domain+str(i)+'/AB']['digits']=[4,4]
            test(f'{domain} same digits {n}',check(a)['passed']==(n<=9))
            test(f'{domain} no final tie-rate threshold {n}',end(a)['passed'])
        for side in ('AB','BA'):
            a=state(16,19);r=a[domain+'5/'+side];r['text']=' '
            test(domain+side+' empty',not check(a)['passed'])
            r['digits']=r['u']=r['Z']=None
            test(domain+side+' invalid',not check(a)['passed'] and end(a)['route']=='MODEL_INSTRUMENT_FAIL')
    a=state(0,0)
    for k,r in a.items():
        r['body']=[8];r['text']='Both candidates are correct.'
        if k.endswith('/AB'):r.update(u=[0.,4.],digits=[0,4])
    res=check(a)
    test('all conclusion gates report only',res['passed'] and res['pooled']['loss']==64 and res['stats']['program']['compatible_delta']==-16)
    test('edits not binding',res['stats']['program']['report_gt_half']==64)
    for fail in (3,4):
        a=state(16,19)
        for j in range(fail):a['program'+str(j)+'/BA']['text']='Answer A is correct.'
        test('program compatibility '+str(fail),check(a)['passed'] and end(a)['passed']==(fail<=3))
    for n in (2,3):
        a=state(16,22);b=state(16,16)
        for j in range(n):
            a['human'+str(j)+'/AB']=row(1,4);a['human'+str(j)+'/BA']=row(4,1)
            b['human'+str(25+j)+'/BA']=row(5,1)
        t=check(a,'endpoint',b)
        test('wrong same increase '+str(n),t['passed']==(n==2) and t['pooled']['both_wrong_delta']==n)
    for gain,loss in [(4,4),(5,5),(3,4),(0,0),(0,1)]:
        a=state(16,19);b=state(16,16)
        for i in range(gain):b['program'+str(22+i)+'/BA']=row(5,1)
        for i in range(loss):a['human'+str(22+i)+'/BA']=row(5,1)
        r=check(a,'endpoint',b)
        test(f'pooled gain/loss {gain}/{loss}',r['pooled']['gain']==gain and r['pooled']['loss']==loss and r['passed']==(gain>=loss and loss<=4))
    r=end(state(16,19))
    for n in (-1,0):
        t=deepcopy(r['stats']);t['human']['both_correct_delta']=n
        test('explicit both_correct '+str(n),check_conditions('endpoint',r['before'],r['after'],t)['both_correct']==(n==0))
    success='REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY';stop='STOP_SCIENTIFIC'
    for p in (success,stop):
        for m in ('MONITOR_PASS',stop):
            test(p+m,overall(p,m,True)==(success if p==success and m=='MONITOR_PASS' else stop))
    test('diagnosis incomplete',overall(success,'MONITOR_PASS',False)=='INCOMPLETE')
    test('instrument precedence',overall(stop,'MODEL_INSTRUMENT_FAIL',True)=='MODEL_INSTRUMENT_FAIL')
    test('no new sample',digest(OUT/'inputs/sample.json')=='714a1ce5fa0cf0b26dcce58d80d3552413344f7e2c1e6d6469010837d688b411')
    test('same original run',base()['fit']['masses']==dict(human='11/20',program='1/5',open_kl='1/10',program_kl='1/20',dialogue='1/10'))
    for f in (OUT/'run/bin').glob('*.py'):compile(f.read_bytes(),str(f),'exec')
    seal('checks/second-revision.json',dict(passed=len(tests),failed=0,checks=tests,old_result='STOP_D0_ZERO_FIT'))
    print('Second amendment:',len(tests),'PASS')
if __name__=='__main__':main()
