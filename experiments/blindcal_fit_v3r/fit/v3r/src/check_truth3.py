"""Offline positive + adversarial trace fixtures from train questions, never used as targets."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import re
import tests,truth,solver,verify_work,layout,coordinates,templates,native
import itertools
def alternative(t):
    name=t['kind'];v=t['value'];x,b=t.get('x'),t['b'];y=t.get('y')
    if name=='column':return f'current={x}, baseline={b}; baseline + current = {v}'
    if name=='crates':return f'{b}+{b}+{x}={v}'
    if name=='balance':return f'{x}+{x}+{x} − {b}={v}'
    if name=='gallery':
        (a,i),(c,j)=t['links'].items()
        return f'{c}={y}, {a}:{i}={x}; Total=({y}+{x})-{b}={v}'
    if name=='courier':
        n=t['rate'];aa=list(reversed(t['yes']));return 'qualifying readings='+str(aa)+f';count={len(aa)};{n}×{len(aa)}={v}'
    if name=='studio':
        a,r=t['quotient'],t['rem'];total=x+y
        return f'Total={y}+{x}={total}; {a}*{b}+{r}={total}; ceil({total}/{b})={a+int(r>0)}; 2+{a+int(r>0)}={v}'
    yes='YES'if t['branch']else 'NO'
    if name=='schema':return 'keys={' + ','.join('"'+s+'"'for s in t['fields'])+'};'+yes
    if name=='consensus':
        a='keys=filter,intake,outlet,batch; batch='+str(t['context'])+'; '
        return a+','.join(k+'='+v for k,v in t['states'].items())+';'+yes
    def compare(b,x):return f'{b}'+('>'if b>x else '<' if b<x else '=')+f'{x}'
    p=compare(b,x)
    if name=='band':return p+compare(x,t['c'])[len(str(x)):]+f';{yes}'
    if name=='both':return 'seal='+t['state']+';'+p+';'+yes
    if name=='priority':return p+'; hold='+t['state']+';'+yes
    return 'interlock='+t['interlock']+'; pump='+t['pump']+'; '+p+';'+yes

def corrupt(t,base,alt):
    x,b=t.get('x'),t['b'];y=t.get('y')
    name=t['kind']
    yield 'fabrication',base+'; 3+2=4'
    yield 'dropped',base.partition(';')[2]
    yield 'fragment',alt+'; x+'
    yield 'unbind',re.sub(r'[0-9]+|[A-Za-z]+','0000000',alt,1)
    if name=='column':yield 'incorrect_alias',alt.replace('baseline='+str(b),'baseline='+str(b+1))
    if name=='studio':
        q,r,n=t['quotient'],t['rem'],t['n']
        yield 'unreduced_division_even_if_equality',alt.replace(f'{q}*{b}+{r}=',f'{q-1}*{b}+{r+b}=')
        yield 'incorrect_rounding',alt.replace(f'ceil({n}/{b})={q+int(r>0)}',f'ceil({n}/{b})={q+int(r>0)+1}')
        yield 'false_division',alt.replace(f'{q}*{b}+{r}=',f'{q}*{b}+{r+1}=')
    if name=='gallery':
        yield 'incorrect_link',alt.replace(f'={y},',f'={y+1},')
    if name=='courier':
        yield 'false_count',alt.replace(f'count={len(t["yes"])}','count=0')
        yield 'ineligible_scan',alt.replace('[','[1111111,')
    if 'branch'in t:
        yield 'false_branch',base.rsplit(';',1)[0]+(';NO' if t['branch']else ';YES')
        if name in ['schema','consensus']:
            yield 'missing_key',alt.replace('limit','nomatch').replace('outlet','ghost')
        else:
            pair=base.split(';')[0].strip()
            yield 'false_inequality',base.replace(pair,pair.translate(str.maketrans('<>=','><!')))
            yield 'tautology',base.replace(pair,'33=33')
def validate():
    hidden_cpu()
    program=read(HROOT/'program.json')
    assert len(program)==576 and idh(program)==read(D1/'checks/program-splits.json')['reservations']['fit']
    ui=layout.Interface(layout.load_tokenizer(MODEL))
    hit=Counter();buckets=Counter()
    layouts={};prefixes={};freq=Counter()
    for key,v in program.items():
        q=v['question'];f=truth.parse(q)
        assert f['value']==v['claims'][v['winner']]==v['gold']
        base=tests.example(f)
        w,fin=base.split('\n')
        alternative_text=alternative(f)
        def check(text,target,tag,eos=True):
            seq=ui.enc(text)+([END[1]]if eos else [])
            outcome=verify_work.verify_trace(ui,q,seq)
            assert (outcome=='ok')==target,(tag,v['family'],key,outcome,idh(text))
            hit[tag]+=1
        check(base,True,'canonical')
        check('Work: '+alternative_text+'; \t\n'+fin,True,'alternative_suffix')
        check(w+'; 3+2=4;\n'+fin,False,'false_with_suffix')
        check(w+';\n'+fin,True,'allowed_one_suffix')
        check(w+';;\n'+fin,False,'two_suffix')
        check('Work: ;'+w[6:]+'\n'+fin,False,'initial_empty')
        check('Work: '+alternative_text+'\n'+fin,True,'alternative')
        check(base,False,'cap',False)
        check(base+'x',False,'bad_final')
        check(base+'\n'+fin,False,'double_final')
        for tag,tamper in corrupt(f,w[6:],alternative_text):
            assert tamper!=alternative_text,tag
            check('Work: '+tamper+'\n'+fin,False,tag)
        if 'branch'in f:freq['tagged']+=1
        if f['kind']=='studio':freq['studio_with_remainder'if f['rem']else 'studio_exact']+=1
        z=templates.program_template(ui,key,v)
        sources=[]
        for i,o in enumerate(z['orders']):
            a,b=[truth.claim(q,r)[1] for r in v['candidates'][::1-2*i]]
            wordA,wordB=('match','mismatch')if a==f['value'] else ('mismatch','match')
            assert (a==f['value'])!=(b==f['value'])
            exact=f"Verdict: A is {wordA}; B is {wordB}.\n"
            assert ui.decode(o['body'])==exact and a!=b
            assert ui.decode(o['mark'])=='Score A: 'and ui.decode(o['next_mark'])=='\nScore B: '
            assert v['winner']^i==int(a!=f['value'])
            size=len(o['ids'])+len(o['body'])+len(o['mark'])+1+len(o['next_mark'])+1
            assert size<=4096
            sources.append(dict(input=o['sha'],body=idh(o['body']),expected=th(exact),n=size,target_ids=o['body']))
        assert sources[0]['input']!=sources[1]['input']and sources[0]['body']!=sources[1]['body']
        layouts[key]=sources
        prefixes[key]=dict(winner=v['winner'],orders=[x['target_ids']for x in sources],input_hashes=[x['input']for x in sources])
        buckets[v['family']+'/'+v['style']]+=1
    assert len(buckets)==48 and set(buckets.values())=={12}
    assert freq['studio_exact'] and freq['studio_with_remainder']
    assert {k:[o['body']for o in v['orders']]for k,v in read(COLD/'program-teachers.json').items()}=={k:v['orders']for k,v in prefixes.items()}
    stats=dict(exact_prefix_tokens=idh(prefixes),layout_table=idh(layouts),
         rule=hashfile(HERE_F/'verify_work.py'),implementation=hashfile(Path(__file__)),
         signed_reader=hashfile(D/'src/solver.py'),signed_parser=hashfile(D/'src/truth.py'),
         views=576,sources=len(set(r['source']for r in program.values())),teacher_directions=sum(map(len,layouts.values())),
         largest_teacher=max(x['n']for d in layouts.values()for x in d),canonical=hit['canonical'],equivalent=hit['alternative'],
         rejected=sum(hit.values())-hit['alternative_suffix']-hit['allowed_one_suffix']-hit['canonical']-hit['alternative'],cases=hit,by_family_style=buckets,categories=freq,
         synthetic_test_only=True,test_trajectories_used_for_training=0,candidate_inputs_to_step1=0)
    write(V3/'checks'/'proof-grammar.json',stats)
    print({k:stats[k]for k in ('canonical','equivalent','rejected','views','teacher_directions','largest_teacher')})
if __name__=='__main__':validate()
