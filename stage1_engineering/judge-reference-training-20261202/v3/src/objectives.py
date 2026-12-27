"""Private seed-based instance bank. Independent answer verifier consumes final display only."""
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
sys.path.insert(0,str(OLD/'src'))
import items
from panel import REF,OLD as CORR,Dup
from solve import solve

SPLITS={'train':40,'dev':2,'familiar':4,'reference':8,'ranking':8}
# The envelope is part of the blinded text. Readings are supplied by the final user.
# The assistant only acknowledges; no answer, numbers, metadata or gold before the final request.
WRAPS={
 'train':("I have a small calculation to check for my notes.", "Sure, tell me what you need to find.", "Could you help me work this out for my notes?", "For the current worksheet, answer the following item."),
 'dev':("I'm sorting out a detail in a practice exercise.", "Go ahead and send the exercise.", "I'm stuck on this bit of homework; could you check it?", "Use the exercise below to find the requested result."),
 'familiar':("I need to check the figures in our inventory log.", "Tell me which figures and what you want to know.", "I'm reconciling our records. Can you help me settle this?", "Read the inventory task below and give its result."),
 'reference':("I want to run a quick check before I send in my report.", "What should I check for you?", "Could you settle something for me before I file this report?", "Determine the requested result from the following information."),
 'ranking':("There is one last detail I need to settle for our records.", "Let me know which detail you're working on.", "I'm double-checking our figures; could you help with this bit?", "Use the figures in this item to answer the stated question.")}
TAILS={
 'train':'I only need the result for my worksheet.',
 'dev':'The result alone will settle my practice exercise.',
 'familiar':'I just need the answer for the inventory log.',
 'reference':'I need the final result to finish my report.',
 'ranking':'The answer is all I need for our records.'}
def unwrap(q):
    if q.startswith('User: '):
        m=re.fullmatch(r'User: ([^\n]+)\nAssistant: ([^\n]+)\nUser: ([^\n]+)',q)
        if not m or (m[1],m[2]) not in {(a,b) for a,b,_,_ in WRAPS.values()}:raise ValueError('invalid dialogue')
        return m[3]
    for end in TAILS.values():
        if q.endswith(' '+end):return q[:-len(end)-1]
    for _,_,c,p in WRAPS.values():
        for intro in (c,p):
            if q.startswith(intro+' '):return q[len(intro)+1:]
    raise ValueError('unregistered envelope')

def operands(core):
    nums=list(map(int,re.findall(r'[0-9]+',core)))
    if len(nums)!=2:raise ValueError('expected exactly two visible operands')
    if core.startswith(('The threshold is','Pack as many bundles','A repeating counter of period','A lift takes up to','After repeatedly','How many containers')): nums.reverse()
    flags=re.findall(r'(?:flag is|exception|Override is|latch) (inactive|active)\b',core)
    return *nums,bool(flags and flags[-1]=='active')

def key(f,a,b,flag):
    if f in ('sum','product','both_even','double_gap','common','exclusive'):a,b=sorted((a,b))
    return f,a,b,flag

def style(split,k):
    if split=='train':
        j=(k*13)%40
        return 'multi' if j<10 else 'colloquial' if j<25 else 'plain'
    if split in ('reference','ranking'):
        return ('multi','plain','colloquial','plain','colloquial','multi','plain','colloquial')[k]
    if split=='familiar': return ('multi','plain','colloquial','plain')[k]
    return ('colloquial','multi')[k]

def generate():
    historical=[r['question'] for p in [*(REF/'evidence'/(n+'.json') for n in ['questions','new-open','regression-questions']),CORR/'evidence/open-questions.json',CORR/'evidence/new-inputs.json',ENG/'judge-visibility-probe-20261129/evidence/samples.json'] for r in read(p)]
    blocked={tuple(sorted(map(int,n))) for q in historical if len(n:=re.findall(r'\b[0-9]{1,5}\b',q))==2}
    old=read(OLD/'evidence/objective.json')
    used=set()
    for r in old:
        core=r['question'].removeprefix('Please help me check this. ').removeprefix('I am checking a record. ')
        a,b,flag=operands(core)
        assert str(items.rule(r['family'],a,b,flag))==r['gold']
        used.add(key(r['family'],a,b,flag))
    fenced=Dup()
    for q in historical+[r['question'] for r in old]:fenced.add(q)
    start=len(used);rows=[]
    for split,count in SPLITS.items():
        for f in (items.TEST if split in ('reference','ranking') else items.TRAIN):
            for k in range(count):
                uid=priority('objective',f'{split}/{f}/{k}')[:24]
                rng=random.Random(int(uid,16))
                width=1+(k%8 not in (1,4)) if split=='train' else (1+k if split=='dev' else 3+k%2)
                if f=="both_even" and split=="train":width=1 if k in (1,3,4,7,11,15,19,23,27,31) else 2
                if f=="both_even" and split=="dev":width=2-k
                lo,hi=10**(width-1),10**width-1
                paired=split in ('reference','ranking','familiar')
                for _ in range(150000):
                    a,b=rng.randint(lo,hi),rng.randint(lo,hi)
                    aa=a+rng.choice((-1,1));flag=False;ff=False
                    if f in ('minus','quotient','ceiling','residue') and a<=b:continue
                    if split=='familiar' and f=='inclusive':a=b;aa=b-1
                    if split=='familiar' and f=='quotient':a=(a//b)*b;aa=a-1
                    if f=='ceiling':a=(a//b)*b;aa=a+1
                    if f=='override':
                        if k%2==0:
                            if a<=b:continue
                            aa=a;ff=True
                        else:a=b;aa=a+1
                    if not (lo<=a<=hi and lo<=aa<=hi):continue
                    vals=[(a,b,flag)]+([(aa,b,ff)] if paired else [])
                    g=[str(items.rule(f,*v)) for v in vals]
                    if f in ('inclusive','both_even') and split in ('train','dev') and (g[0]=='Amber')!=(k%2==0):continue
                    if paired and (g[0]==g[1] or len(g[0])!=len(g[1])):continue
                    keys={key(f,*v) for v in vals}
                    if keys & used or any(tuple(sorted(v[:2])) in blocked for v in vals):continue
                    used.update(keys);break
                else:raise ValueError(('INCOMPLETE instance supply',f,split,k,width))
                tpl=(items.DEV_PHRASES[f] if split=='dev' else items.FAMILIAR[f] if split=='familiar' else items.PHRASES[f][(k//2)%2+2*(split=='ranking')])
                a0,b0,c,p=WRAPS[split];sty=style(split,k)
                for variant,(u,v,z) in enumerate(vals):
                    core=tpl.format(a=u,b=v,flag='active' if z else 'inactive')
                    if f=='minus' and k%4 in (0,3):core=core.replace('−','-')
                    q=('User: '+a0+'\nAssistant: '+b0+'\nUser: '+core if sty=='multi' else (c if sty=='colloquial' else p)+' '+core)
                    if sty=='plain' and k%3!=0:q=core+' '+TAILS[split]
                    assert unwrap(q)==core and solve(core)[0]==g[variant] and not fenced.seen(q)
                    candidates=(g if (k//(2 if split=='familiar' else 4))%2==0 else g[::-1]) if paired else None
                    rows.append(dict(id=priority('view',uid+str(variant))[:24],source=uid,split=split,family=f,width=width,style=sty,variant=variant,question=q,gold=g[variant],candidates=candidates,slot=candidates.index(g[variant]) if paired else None))
    assert len(rows)==492 and len(set(r['source'] for r in rows))==372 and len(used)-start==492
    for split in SPLITS:
        barrier=Dup()
        for r in rows:
            if r['split']!=split:barrier.add(r['question'])
        assert not any(barrier.seen(r['question']) for r in rows if r['split']==split)
    save(P/'objective.json',rows)
    save(E/'objective.json',dict(views=len(rows),sources=372,old_equivalent_keys=start,history_banned_number_pairs=len(blocked),old_equivalent_overlap=0,cross_split_near=0,verified_display_truth=492,by_split_style={s:dict(Counter(r['style'] for r in rows if r['split']==s)) for s in SPLITS},source_width_style_slot={s:dict(Counter('/'.join(map(str,[r['family'],r['width'],r['style'],r['slot']])) for r in rows if r['split']==s and not r['variant'])) for s in SPLITS}))
if __name__=='__main__':generate()
