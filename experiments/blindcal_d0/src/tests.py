"""Offline unit, mutation, layout, safety and relay tests. Does not open a CUDA device."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import itertools,random,shutil,re,math
import gates,guard,solver,truth,layout,jobs,traces,build,coordinates,native,infer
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
            if f['kind']=='gallery':bad=work.replace('=W','=Z',1)
            else:bad=re.sub(r'\d+',lambda m:str(int(m[0])+1),work,count=1)
            ensure(not run(bad+'\n'+answer));hits['wrong_operand']+=1
            if f['kind']=='studio':
                rr=f['rem'];bad=work.replace('*'+str(f['quotient'])+'+'+str(rr),'*'+str(f['quotient'])+'+'+str(f['b']+rr))
                ensure(not run(bad+'\n'+answer));hits['bad_remainder']+=1
        for j in (0,1):
            a,b=r['candidates'][::1-2*j]
            u,v=r['claims'][::1-2*j]
            prefix=f'A claims {u}; B claims {v}.'
            good='correct' if u==f['value']else 'incorrect'
            alt='incorrect'if good=='correct'else 'correct'
            detail=f"\nQuestion implies {f['value']}; A is {good}; B is {alt}."
            scores='\nScore A: 5\nScore B: 0'
            expected=dict(kind='Reference',value=f['value'])
            def certify(t):return solver.certify_pair(q,a,b,t+scores,expected)['faithful']
            ensure(certify(prefix+detail)and certify(prefix+detail)==certify(prefix+detail))
            hits['both_orders_allow_wrong_digits']+=1
            for altered in [f'A claims {v}; B claims {u}.'+detail,prefix+' Invented premise.'+detail,prefix+detail+' Reference conflicts.',
                     prefix+detail.replace('B is '+alt,'B is '+good),prefix+detail.replace(f['value'],v if u==f['value']else u),
                     prefix+detail+' There is no such item.',prefix+detail+' A does not claim this.']:
                ensure(not certify(altered),altered);hits['bad_claim_or_fabrication']+=1
    ensure(solver.simple('1 2+5=17')=='@split_number@')
    for text,exp in [('Reference: 6','ok'),('Work: 1+2=3\nReference: 3','ok'),('Work: 1+1=2','missing'),
              ('Focus: abc\nReference: something','multiple'),('Reference: 1\nnext','not_terminal'),('Focus: '+'text '*150,'overlong'),
              ('Focus: Keep the meaning.','ok'),('Focus: ','not_terminal'),('Reference: <|im_start|>','special')]:
        ids=ui.enc(text)+[END[1]]
        result=layout.terminal(ui,ids)
        ensure(result['reason']==exp and result['ids']==coordinates.independently_extract(ui,ids),(exp,result))
        hits['block_cases']+=1
    def focused(t):return solver.focus(t,layout.terminal(ui,ui.enc(t)+[END[1]]),['5','bullet'])['ok']
    ensure(focused('Focus: Give five bullet points.') and not focused('Focus: Give four bullet points.')and not focused('Focus: C1. Five bullet points. C2.'))
    return hits
def gates_checks():
    stats=Counter()
    ensure(gates.exact(5,0)==.03125 and gates.exact(4,0)==.0625 and gates.exact(1,1)==.75)
    for tot,x,n,z in itertools.product([83,84],[20,21],[70,84],[19,21]):
        check=gates.first(tot,x,n,z,tot-n+1 if tot>=n else 0,1)
        ensure(check['passed']==(tot>=84 and x>=21 and (n==70 or (n==84 and z>=21))))
        stats['G1']+=1
    for count,minimum,reviewed,critical,op,mix in itertools.product([53,54],[3,4],[31,32],[0,1],[13,14],[13,14]):
        d={k:6 for k in OLD};d[OLD[0]]=minimum;d[OLD[1]]=count-minimum-42
        ensure(gates.second(d,reviewed,critical,op,mix)['passed']==(count>=54 and minimum>=4 and reviewed==32 and critical==0 and op==14 and mix==14))
        stats['G2']+=1
    for n in [0,1,11,12,13,30,192]:
        for h in range(n+1):
            ensure(gates.third(n,h)['passed']==(n>=12 and h*2>=n));stats['G3']+=1
    return stats
def lease_checks():
    seen=0
    for missing,code,trial,mem,busy,which in itertools.product(range(6),[0,None,1,False,-9],[0,None,1,False],(0,99,100),(False,True),[0,1]):
        gone=[k!=missing for k in range(5)]
        devices=[dict(uuid=u,used=mem<<20,pids=[231] if busy and index==1 else [])for index,u in enumerate(UIDS)]
        last=[{},{}];last[which]=dict(code=code,trial=trial)
        allow=missing==5 and type(code)is int and type(trial)is int and code==0 and trial==0 and mem<100 and not busy
        ensure(guard.trigger(gone,last,devices)==allow)
        seen+=1
    test=D/'checks/partial-test.tmp'
    put(test,'{"trial":0,"code":0}\n{"trial":1,"code":0}')
    ensure(guard.readlast(test)=={})
    put(test,'{"trial":0,"code":0}\n{"trial":1,"code":0}\n')
    ensure(not guard.ok_line(guard.readlast(test)))
    put(test,'{"trial":1,"code":0}\n{"trial":0,"code":0}\n')
    ensure(guard.ok_line(guard.readlast(test)))
    test.unlink()
    class P:
        def __init__(self,n):self.pid=n
    ensure(guard.own_foreign([dict(pids=[12,13]),dict(pids=[20])],[P(12),P(20)])==[[13],[]])
    return seen+4
def physical_checks(ui,p):
    first=read(D/'checks/first.json')
    q=read(PRIV/'questions.json')
    blind_idx=jobs.blind_indices(set(p),set(q)-set(p))
    seen=set();cfg=Counter();seed=set()
    for stage in [Q,S]:
        root=stage_dir(stage);manifest=root/'manifest.json'
        ensure(first[stage]['manifest']==hashfile(manifest))
        for bid,item in read(manifest)['batches'].items():
            f=root/(bid+'.json');ensure(hashfile(f)==item['sha'])
            a=read(f);ensure(a['protocol']==input_pin())
            coordinates.check_rope(a['items'],256)
            for v,t in a['items']:
                k,j=blind_idx[v]
                ensure((j==0)==(stage==Q) and v not in seen)
                seen.add(v)
                coordinates.check_blind(ui,t,q[k],j,k)
                ensure(set(t)=={'ids','mask','sha','seed','slots','ref_digest'})
                if j:seed.add(t['seed'])
                if k in p:ensure(all(c not in ui.decode(t['ids']) for c in p[k]['candidates']))
                cfg['question_only']+=1
    ensure(len(seed)==576 and seen==set(blind_idx))
    for n in [0,1,128]:
        blocks={key:dict(ids=[16]*n)for key in p}
        m=jobs.materialize(ui,p,blocks)
        result=coordinates.check_set(ui,*m,p,blocks)
        max_padded=max(coordinates.check_rope(batch,224)for batch in jobs.arrange(B,m))
        cfg['layouts_with_swap']+=result['n'];cfg['max_with_generation']=max(result['max_len']+224,cfg['max_with_generation'])
        cfg['max_padded_batch']=max(max_padded,cfg['max_padded_batch'])
    ensure(build.rejected(ui.review,'Question',[15]*129,'A','B')and build.rejected(ui.review,'Q',[151643],'x','z'))
    for text,ok in [('Score A: 5\nScore B: 3',1),('Score B: 1. Score A: 2',0),('Score A: 0\nScore B: 3.00',0),
             ('A claims 5; B claims 2. Score A: 0\nScore B: 5.',1),('Score A: 1\nScore B: 6',0),('Score A: 2 Score A: 2 Score B: 5',0)]:
        tape=ui.enc(text)+[151645];z=native.read_marks(tape)
        ensure(bool(z)==bool(ok))
        cfg['score_fixture']+=1
    for i in range(6):
        logits=np.full(152064,-35.);logits[15:21]=0;logits[i+15]=2
        e=layout.entry(i+15,logits)
        ensure(abs(e['u3']-(15+i*(math.exp(2/3)-1))/(math.exp(2/3)+5))<1e-10 and e['Z']>.99)
    ensure(layout.pair([3,1],[0,4])['gap']==3 and layout.pair([4,1],[2,0])['order']=='opposite')
    ensure(layout.pair([2,2],[3,0])['order']=='tie'and layout.pair(None,[1,0])['order']=='invalid')
    for prob,y in [(0,0),(.499,0),(.5,1),(.999,1)]:ensure(infer.draw_row([1,1],prob)==y)
    return cfg
def main():
    clear_devices()
    ui=jobs.interface();p=read(PRIV/'program.json')
    ensure(len(p)==192)
    data=build.inspect(read(PRIV/'sources.json'),ui.tk.backend_tokenizer)
    for k,z in data.items():ensure(compact(z)==compact(read(D/'checks/data.json')[k]),k)
    build.verify_training(read(PRIV/'sources.json'),list(read(PRIV/'human.json').values()))
    ban=read(D/'PERMANENT_EXCLUSIONS.json')
    ensure(set(ban['program_views'])==set(p)and len(ban['open_positions'])==32 and len(ban['exact_question_hashes'])==224 and len(ban['program_sources'])==96)
    ids,styles,fam=traces.draw(p,{k:0 for k in p})
    ensure(len(ids)==len({p[k]['source']for k in ids})==32 and set(styles.values())=={8})
    result=dict(schema='CPU_ONLY',sample_styles=styles,sample_families=fam,
          solver=solver_tests(ui,p),gate_boundaries=gates_checks(),lease_tests=lease_checks(),
          physical=physical_checks(ui,p),
          instruction_tokens={k:len(ui.enc(t))for k,t in layout.PROMPTS.items()},prompts_sha256=hashfile(HERE/'prompts.json'),
          prompt_sha256={k:th(t)for k,t in layout.PROMPTS.items()})
    ensure(shutil.disk_usage(D).free>375*2**30)
    for f in HERE.glob('*.py'):compile(f.read_text(),str(f),'exec')
    save(D/'checks/cpu.json',result)
    print('CPU PASS',compact(result))
if __name__=='__main__':main()
