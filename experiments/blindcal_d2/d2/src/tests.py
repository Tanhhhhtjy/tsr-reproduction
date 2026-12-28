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

def contracts(ui):
    h=Counter()
    for a,b,c,w,l in itertools.product([0,18,19,20],[0,20,21],[20,21],[0,1,2],[0,1]):
        if a>b:continue
        assert metrics.gate_A(a,b,c,w,l)['passed']==(b>0 and a/b>=.95 and c>=21 and w>l)
        h['D2A_boundaries']+=1
    for f,k,r,a,b,z in itertools.product([False,True],[[0.]*3,[.01,0,0]],[.1999,.20],[0,15,16],[11,12,15,16,17],[1,2]):
        assert metrics.gate_B(f,k,r,a,b,z)['passed']==(f and not any(k) and r>=.2 and b>=16 and b>a and z<=1)
        h['D2B_boundaries']+=1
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
    assert native.correct(layout.pair([1.,3.],[3.,1.])['gap'],1)
    assert not native.correct(layout.pair([1.,3.],[1.,3.])['gap'],1)
    assert not native.correct(layout.pair(None,[1.,3.])['gap'],0)
    return h
def lease():
    cases=0
    for a,b,c,d,e,f,g,h,i,j,k in itertools.product([False,True],repeat=11):
        bind=dict(master=guard.MASTER,job=[2,'eval',1] if a else [3,'eval',1],pair=9)
        last=dict(success_line=dict(code=0 if b else 1,trial=0,ids=[0,1],uuid=UIDS),foreign=not c,ok_present=d,same=e,job=bind['job'])
        dev=[dict(uuid=u,pids=[] if f or z else [113],used=3<<20 if g else 100<<20) for z,u in enumerate(UIDS)]
        wave=dict(selected=not h,readable=i)
        assert guard.trigger({9:j,10:k},last,dev,wave,bind)==all((a,b,c,d,e,f,g,h,i,j,k));cases+=1
    assert guard.next_pair((2,'eval',2))==(3,'train',0)
    assert not guard.next_pair((3,'eval',1))
    assert guard.selected({'selected':[0,1]}) and not guard.selected({'selected':None})
    assert not guard.vacant([dict(uuid='fake',pids=[],used=0)]*2)
    return dict(cases=cases)
def physical(ui):
    w,h,p,hm=jobs.corpus()
    raw=jobs.load_inputs(Q)
    for ch in jobs.batches(Q,jobs.question_rows(ui)):
        for i,z in ch:assert raw[i]==z
    assert len(raw)==256
    assert not metrics.intrusion(layout.PROMPTS['B_open'])
    assert metrics.intrusion('Verdict: A is mismatch; B is match.')
    assert not metrics.intrusion('Both give precise examples.')
    ids=lambda t:ui.enc(t)+[151645]
    for bad in ['','Claim:','Claim: 5\nClaim: 7','Claim: 5\ncoda','Claim: '+'after '*45]:
        assert not layout.take_claim(ui,ids(bad))['valid']
    for t in ['Crimson','637','alpha','NONE']:
        y='Listed: direct\nClaim: '+t
        v=layout.take_claim(ui,ids(y))
        assert v['valid'] and v['formatted'] and v['value']==t and ui.decode(v['ids']).strip()==t
    for bad in ['<|im_start|>','   ','<@CB@>']:
        try:ui.extract(bad)
        except ValueError:pass
        else:raise RuntimeError('unexpected binding')
    results={}
    for post in [False,True]:
        a,b=jobs.participants(post)
        st,cs=(U,V)if post else (B,C)
        for variant in ('open','all_reference','fallback'):
            memo=layout.note(ui,ids({'open':'Focus: clarity','all_reference':'Reference: 4','fallback':'none'}[variant]))
            notes={k:memo for k in b}
            if not post:
                notes.update({k:(layout.key_note(ui,v['gold'])if variant!='fallback' else memo) for k,v in a.items()})
            expected={jobs.cid(t,cs):layout.take_claim(ui,ids(templates.claim_body(t,v,p)))for r in a.values()for t,v,p in zip(r['candidates'],r['claims'],r['positions'])}
            cache={}
            for ch in jobs.batches(cs,jobs.extractor_rows(ui,notes,post)):
                for code,z in ch:
                    assert not z['slots']and z['ref_digest']is None and code not in cache
                    cache[code]=expected.get(code,layout.take_claim(ui,ids('Claim: NONE')))
            assert len(cache)==len(a)+(2*len(b) if variant=='all_reference' else 0)
            items=list(jobs.batches(st,jobs.reviews(ui,notes,cache,post)))
            assert sum(map(len,items))==NREQ[st]
            peaks={kind:max([len(z['ids'])+jobs.capacity(st,z)for ch in items for code,z in ch if z['kind']==kind]or[0]) for kind in ('B_open','B_obj')}
            assert max(peaks.values())<=4096
            results[st+'/'+variant]=dict(batches=len(items),caps=peaks,C=len(cache),B=NREQ[st])
    return dict(only_questions=len(raw),exercised=results)
def run():
    clear_devices()
    ui=jobs.interface(); w,_,tr,_=jobs.corpus()
    r=dict(passed=True,cpu_only=True,d2_generated=0,checked_files=digest_code(),lease=lease(),contracts=contracts(ui),
           solver=solver_tests(ui,{**w,**tr}),physical=physical(ui))
    if not (D/'freeze.json').exists():save(D/'checks/cpu.json',r)
    print(compact({k:v for k,v in r.items()if k!='checked_files'}))
if __name__=='__main__':run()
