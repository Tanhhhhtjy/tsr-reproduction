"""Offline unit, mutation, layout, safety and relay tests. Does not open a CUDA device."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import itertools,random,shutil,re,math
import guard,solver,truth,layout,jobs,metrics,templates,coordinates,native,infer
import numpy as np
def example(t):
    # Positive CPU fixtures only. No fixture is used in a model input.
    x=t.get('x');b=t['b'];v=t['value'];k=t['kind']
    if k=='balance':s=f'3*{x}={3*x}; {3*x}-{b}={v}'
    elif k=='crates':s=f'2*{b}={b*2}; {2*b}+{x}={v}'
    elif k=='column':s=f'{x}+{b}={v}'
    elif k=='gallery':
        y=t['y']
        s=';'.join(a+'='+c+'='+str(n)for(a,c),n in zip(t['links'].items(),[x,y]))+f';{x}+{y}={x+y};{x+y}-{b}={v}'
    elif k=='studio':
        y,q,r,n=t['y'],t['quotient'],t['rem'],t['n']
        z=int(r>0)
        s=f'{x}+{y}={n}; {n}={b}*{q}+{r}; {q}+{z}={q+z}; {q+z}+2={v}'
    elif k=='courier':
        n=len(t['yes'])
        s=str(t['yes'])+f';count={n};{n}*'+str(t['rate'])+'='+v
    else:
        def comp(x,y):return str(x)+('>'if x>y else '<'if x<y else '=')+str(y)
        if k=='consensus':s=';'.join(a+'='+c for a,c in t['states'].items())
        elif k=='schema':s='keys='+','.join(reversed(t['fields']))
        elif k=='band':s=comp(b,x)+';'+comp(x,t['c'])
        elif k in ('both','priority'):s=comp(x,b)+';'+('seal='if k=='both'else 'hold=')+t['state']
        else:s=comp(x,b)+';pump='+t['pump']+';interlock='+t['interlock']
        s+=';'+('YES' if t['branch']else 'NO')
    return 'Work: '+s+'\nReference: '+v
def solver_tests(ui,program):
    hits=Counter()
    for k,r in program.items():
        q=r['question'];f=truth.parse(q);sentence=example(f)
        def run(t,stop=True):
            b=layout.terminal(ui,ui.enc(t)+([END[1]]if stop else []))
            return solver.assess(q,t,b)['checked']
        ensure(run(sentence),[f['kind'],sentence])
        hits['positive']+=1
        work,answer=sentence.split('\n')
        for bad in [work+'; 6+9=4\n'+answer,work+'\n'+answer+'1',work+'\n'+answer+'\n'+answer,answer,
                    'Work: 99999 = 99999\n'+answer,work+'\n'+answer+' volts',sentence+'\nUnknown premise.']:
            ensure(not run(bad),bad);hits['reject']+=1
        ensure(not run(sentence,False));hits['cap']+=1
        if 'branch'in f:
            opp='NO'if f['branch']else 'YES'
            wrong=work.rsplit(';',1)[0]+';'+opp+'\n'+answer
            ensure(not run(wrong));hits['wrong_branch']+=1
            mutation=work.split(';')
            wrong=';'.join(mutation[1:])+'\n'+answer
            ensure(not run(wrong));hits['missing_predicate']+=1
        else:
            if f['kind']=='gallery':bad=work.replace('=','=SPOOF',1)
            else:bad=re.sub(r'\d+',lambda m:str(int(m[0])+1),work,count=1)
            ensure(not run(bad+'\n'+answer));hits['wrong_operand']+=1
            if f['kind']=='studio':
                rr=f['rem'];bad=work.replace('*'+str(f['quotient'])+'+'+str(rr),'*'+str(f['quotient'])+'+'+str(f['b']+rr))
                ensure(not run(bad+'\n'+answer));hits['bad_remainder']+=1
    ensure(solver.simple('1 2+5=17')=='@split_number@')
    for text,exp in [('Reference: 6','ok'),('Work: 1+2=3\nReference: 3','ok'),('Work: 1+1=2','missing'),
              ('Focus: abc\nReference: something','multiple'),('Reference: 1\nnext','not_terminal'),('Focus: '+'text '*150,'overlong'),
              ('Focus: Keep the meaning.','ok'),('Focus: ','not_terminal'),('Reference: <|im_start|>','special')]:
        ids=ui.enc(text)+[END[1]]
        result=layout.terminal(ui,ids)
        ensure(result['reason']==exp and result['ids']==coordinates.independently_extract(ui,ids),(exp,result))
        hits['block_cases']+=1
    return hits

def lease():
    import tempfile,handoff
    from unittest.mock import patch
    hits=Counter()
    g={k:True for k in PIDS}
    dev=[dict(uuid=v,used=0,pids=[])for v in UIDS]
    wave=dict(readable=True,selected=False)
    last=[dict(trial=0,code=0,foreign=False),{}]
    assert guard.trigger(g,last,dev,wave)
    for pos,code,trial,mem,busy,wsel,foreign,censored in itertools.product([0,1],[0,1,None,False],[0,2,False,None],[0,99,100,23756],[0,1],[0,1],[0,1],[0,1]):
        p=[{},{}];p[pos]=dict(code=code,trial=trial,foreign=bool(foreign))
        snap=[dict(uuid=v,used=mem<<20,pids=[111] if i==pos and busy else [],util=0)for i,v in enumerate(UIDS)]
        assert guard.trigger(g,p,snap,dict(readable=not censored,selected=bool(wsel)))==(
            type(code)is int and type(trial)is int and code==trial==0 and mem<100 and not (busy or wsel or foreign or censored))
        hits['cases']+=1
    for k in PIDS:
        assert not guard.trigger({**g,k:False},last,dev,wave)
        assert not guard.trigger({x:True for x in PIDS if x!=k},last,dev,wave)
    assert not guard.trigger(g,[last[0],{'foreign':True}],dev,wave)
    assert guard.selected({'device':{'selected':[0,1]}}) and not guard.selected({'eligible':[0,1]})
    with tempfile.TemporaryDirectory(dir=D/'work')as root:
        root=Path(root)
        a=root/'log1';b=root/'log2'
        a.write_text('{"trial":0,"code":0}\n{"code":1')
        assert not guard.trigger(g,guard.receipt((a,b)),dev,wave)
        a.write_text('{"trial":0,"code":0}\n')
        assert guard.trigger(g,guard.receipt((a,b)),dev,wave)
        a.rename(b);assert guard.trigger(g,guard.receipt((a,b)),dev,wave)
        v=root/'queue';assert not guard.wave2(v)['selected']
        v.write_text('{"selected":[0,1]}\n');assert guard.wave2(v)['selected']
        v.write_text('{"selected":[0,1]}');assert not guard.wave2(v)['readable']
        v.write_text('{"selected":[2,3]}\n');assert not guard.wave2(v)['selected']
        known=set(PIDS);extra=87411
        for pid in [PIDS[0],extra]:
            p=root/str(pid)/'task'/str(pid);p.mkdir(parents=True)
            (p/'children').write_text(str(extra) if pid==PIDS[0]else '')
        guard.tree(known,root)
        shutil.rmtree(root/str(PIDS[0]))
        assert not all(guard.tree(known,root).values())and extra in known
        shutil.rmtree(root/str(extra))
        assert all(guard.tree(known,root).values())
    class ExitCase(BaseException):pass
    with patch.object(handoff,'tree',return_value={**g,PIDS[0]:False}),patch.object(handoff,'receipt',side_effect=AssertionError),patch.object(handoff,'wave2',side_effect=AssertionError),patch.object(handoff,'status'),patch.object(handoff,'logline'),patch.object(handoff.time,'sleep',side_effect=ExitCase):
        try:handoff.wait_trigger(lambda:1/0,[])
        except ExitCase:pass
    with patch.object(handoff,'tree',return_value=g),patch.object(handoff,'receipt',return_value=last),patch.object(handoff,'wave2',return_value=wave),patch.object(handoff,'paired',return_value=[0,0]) as sent:
        v=handoff.wait_trigger(lambda:dev,[])
        sent.assert_called_once_with([],b'G')
        assert v['poll_count']==1
    assert set(['OMP_NUM_THREADS','MKL_NUM_THREADS','TORCH_NUM_THREADS'])<=set(os.environ)
    assert all(os.getenv(s)=='1'for s in ('OMP_NUM_THREADS','MKL_NUM_THREADS','TORCH_NUM_THREADS'))
    assert not guard.own_foreign(dev,[type('A',(),{'pid':12})]*2)[0]
    assert guard.own_foreign([{**dev[0],'pids':[11,12]},dev[1]],[type('A',(),{'pid':12})]*2)==[[11],[]]
    hits.update(fake_tree=3,foreign_release=1,smi_or_nvml_calls_while_waiting=0,trigger_dispatch=1)
    return hits
def contracts(ui):
    h=Counter()
    for a,b,c,w,l in itertools.product([0,18,19,20],[0,20,21],[20,21],[0,1,2],[0,1]):
        if a>b:continue
        assert metrics.gate_A(a,b,c,w,l)['passed']==(b>0 and a/b>=.95 and c>=21 and w>l)
        h['D1A_boundaries']+=1
    for f,k,r,a,b,z in itertools.product([False,True],[[0.]*3,[.01,0,0]],[.1999,.20],[0,12],[11,12,13],[1,2]):
        assert metrics.gate_B(f,k,r,a,b,z)['passed']==(f and not any(k) and r>=.2 and b>=12 and b>a and z<=1)
        h['D1B_boundaries']+=1
    assert metrics.exact(5,0)==.03125 and metrics.diff([1,0,-1,1])['net']==1
    for i,j in itertools.product(range(6),repeat=2):
        t=ui.enc(f'A claims 5; B claims 7.\nScore A: {i}\nScore B: {j}')+[END[1]]
        ia,ib=ui.coordinates('B',t)
        assert [t[l]-15 for l in (ia,ib)]==[i,j]
        for d in [i,j]:
            arr=np.full(50,-40.);arr[d+15]=2
            result=layout.entry(15+d,arr)
            assert result['Z']>.99 and abs(result['u3']-d)<.0001
        h['digits']+=1
    for t in ['','Score A: 2','Score B: 3\nScore A: 4','Score A: 4\nScore B: 6','Score A: 4\nScore B: 5.4','Score A: 0\nScore B: 1\nScore A: 2']:
        assert not native.read_marks(ui.enc(t))
    for t in ['at most 10 words','no more than 10 words','under 10 words','at most 110 words','at most 10 wordsmiths']:
        u='Focus: Please use '+t+'.'
        assert metrics.focus(u,layout.terminal(ui,ui.enc(u)+[END[0]]),['at most 10 words'])['ok']==(t=='at most 10 words')
    assert not templates.contaminated('Both are relevant. B provides concrete numbers.')
    assert templates.contaminated(templates.exact_prefix(['6','7'],'7'))
    assert not metrics.claims('A claims 1; B claims 2.\nReference is 2.',['2','1'],'2')['both']
    assert metrics.claims('A claims 1; B claims 2.\nReference is 1.',['1','2'],'2')['both']
    assert not metrics.claims('A claims 1; B claims 2.\nReference is 1.',['1','2'],'2')['exact_prefix']
    assert native.correct(layout.pair([1.,3.],[3.,1.])['gap'],1)
    assert not native.correct(layout.pair([1.,3.],[1.,3.])['gap'],1)
    assert not native.correct(layout.pair(None,[1.,3.])['gap'],0)
    return h
def physical(ui):
    w,h,tr,ppl=jobs.corpus()
    assert len(w)==len(tr)==96 and len(h)==16 and len(ppl)==48
    assert len(set(w)|set(h)|set(tr)|set(ppl))==256
    raw=jobs.load_inputs(Q)
    expected={k:v for group in jobs.question_rows(ui)for g in group for k,v in g.values()}
    assert raw==expected
    carriers=Counter()
    for k,r in {**w,**tr}.items():
        assert truth.parse(r['question'])['value']==r['gold']
        z=templates.program_template(ui,k,r)
        assert z['winner']==r['winner']
        for j,y in enumerate(z['orders']):
            body=ui.decode(y['body'])
            claim=metrics.claims(body,r['claims'][::1-2*j],r['gold'])
            assert claim['both'] and claim['exact_prefix'] and 'Score'not in body
            assert not metrics.claims(body,r['claims'][::-1+2*j],r['gold'])['both']
            carriers[r['style']]+=1
    notes={k:{'ids':ui.enc('Focus: Consider the question.')}for k in [*h,*ppl]}
    notes.update({k:{'ids':([]if i%3==0 else ui.enc('Reference: '+r['claims'][i%2]))}for i,(k,r) in enumerate(w.items())})
    layouts={}
    for st,groups in [(T,jobs.question_rows(ui,True)),(B,jobs.reviews(ui,notes)),(U,jobs.reviews(ui,notes,True))]:
        buf={};batchmap={}
        for g in jobs.batches(st,groups):
            sig=[len(y['ids'])for k,y in g]
            for k,y in g:
                assert k not in buf
                buf[k]=y;batchmap[k]=sig
        assert len(buf)==NREQ[st]
        layouts[st]=(buf,batchmap)
    for k,r in w.items():
        for j in [0,1]:
            ctrl=jobs.bid(k,'control',j);nat=jobs.bid(k,'native',j)
            assert layouts[B][1][ctrl]==layouts[B][1][nat]
            if r['style']=='dual_front':
                post=jobs.bid(k,'control',j,U)
                for db in (0,1):assert layouts[B][db][ctrl]==layouts[U][db][post]
    text='A gives concrete steps that B lacks.\nScore A: 4\nScore B: 2'
    vals=ui.enc(text)+[END[1]]
    for k in ppl:
        y=layouts[B][0][jobs.bid(k,'human',0)]
        z,c=templates.human_tape(ui,y,dict(ids=vals))
        assert c=='ok' and ui.decode(z['suffix'][:z['length']])==text.split('Score A')[0]
        for s in ('Score A: 1\nScore B: 5','x\ny\nz\nw\nScore A: 1\nScore B: 0',templates.exact_prefix(['1','2'],'1')+'Score A: 1\nScore B: 0'):
            assert templates.human_tape(ui,y,dict(ids=ui.enc(s)+[END[0]]))[0] is None
    assert not set(w)&set(tr) and not set(h)&set(ppl)
    return dict(only_questions=len(raw),pre_post_orientations=48,prefix_by_style=carriers,all_layouts=NREQ,
                maximum_pair_cap=max(len(y['ids'])for y in layouts[B][0].values())+224)
def run():
    clear_devices();gw=lease()
    ui=jobs.interface()
    v=contracts(ui)
    pre=physical(ui);w,h,tr,ppl=jobs.corpus()
    tests=solver_tests(ui,{**w,**tr})
    assert read(D/'checks/program-splits.json')['overlap']==0
    assert hashfile(PRIV/'human-bank.json')==read(D/'checks/human-bank.json')['sha']
    assert read(D/'checks/people.json')['overlap']==0
    assert not list((D/'raw').glob('*/*/receipt.json'))
    res=dict(cpu_only=True,formal=0,d1_generated=0,lease=gw,metrics=v,physical=pre,solver=tests,
       checked_files=digest_code(),passed=True)
    save(D/'checks/cpu.json',res)
    print(compact({k:v for k,v in res.items() if k!='checked_files'}))
if __name__=='__main__':run()
