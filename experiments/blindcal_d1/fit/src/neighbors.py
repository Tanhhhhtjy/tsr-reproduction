"""Training-only hard neighbors from one fixed draw. Never make a synthetic wrong answer.

Probe exposes neither key nor gold label to the answering model. Only short,
fully machine-verifiable final answers are accepted. Any extra assertion makes
that sample ineligible. Raw answer IDs, punctuation, case and whitespace survive.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import itertools,re,random
from collections import defaultdict
import truth,layout,jobs
from fractions import Fraction
SOURCES=288
K=4
LIMIT=24
SAMPLER='Give only the final answer to the question. Write one number or the exact tag, with no reasoning or additional claims.'
TAX={'number':('studio','courier','gallery','balance','crates','column'),
     'logic':('both','band','priority','unless_mutex'),'record':('schema','consensus')}
def kind(f):
    return next(k for k,a in TAX.items()if f in a)
def groups(program):
    root=defaultdict(list)
    for k,t in program.items():root[t['source']].append(k)
    assert len(root)==288 and all(len(keys)==2 for keys in root.values())
    return {src:sorted(keys,key=lambda j:stable('neighbor-target',j))[0]for src,keys in sorted(root.items())}
def sampler_inputs(ui,program):
    input_rows={};pairs={}
    for parent,k in groups(program).items():
        q=program[k]['question'];ui.check_text(q)
        # System content is fixed. Deliberately exclude the existing candidates and answer key.
        x=ui.enc(ui.chat(SAMPLER,q))
        assert ui.decode(x)==ui.chat(SAMPLER,q) and len(x)+LIMIT<=4096
        d=jobs.render(x,[1]*len(x),[])
        pairs[k]=[]
        for j in range(K):
            opaque=stable('neighbor-sample',k,j)
            seed=int(stable('neighbor-seed',k,j)[:15],16)
            input_rows[opaque]=dict(**{f:v for f,v in d.items()if f!='seed'},seed=seed)
            pairs[k].append(opaque)
    assert len(pairs)==SOURCES and len(input_rows)==K*SOURCES==len({z['seed'] for z in input_rows.values()})
    assert len({t['sha']for t in input_rows.values()})==SOURCES
    return input_rows,pairs
def parse(t,text):
    if not text.isascii() or not text.strip()or len(text)>120:return None
    # Non-trivial text, negations, disclaimers, incorrect reasons and malformed output are never used.
    m=re.fullmatch(r'([ \t]*)(?:(The answer is |My answer is |Answer: |Final answer: ))?([A-Za-z]+|0|[1-9]\d{0,8})(\.?)([ \t]*\n?)',text)
    if not m:return None
    v=m[3]
    if 'branch'in t:
        if v not in (t['first'],t['second']):return None
    elif not v.isdecimal():return None
    return dict(value=v,correct=v==t['value'],shape=(text[:m.start(3)],text[m.end(3):]),n=len(text))
def admissible(ui,q,row):
    if not row.get('ids')or len(row['ids'])>LIMIT or row['ids'][-1]not in END:return None
    if any(v in ui.special for v in row['ids'][:-1]):return None
    ans=ui.decode(row['ids'][:-1])
    result=parse(truth.parse(q),ans)
    if result is None:return None
    return dict(**result,verbatim=ans)
def candidate_pair(ui,p,r,names,rows):
    a=[(k,admissible(ui,p['question'],rows[k]))for k in names]
    live=[(n,t) for n,t in a if t]
    options=[]
    for (i,y),(j,z) in itertools.combinations(live,2):
        if z['correct']==y['correct'] or z['shape']!=y['shape']:continue
        # Prefer exact length identity. A 20% maximum gap holds for both token and byte length.
        p1,p2=y['n'],z['n']; t1,t2=len(rows[i]['ids'])-1,len(rows[j]['ids'])-1
        if min(Fraction(min(p1,p2),max(p1,p2)),Fraction(min(t1,t2),max(t1,t2)))<Fraction(4,5):continue
        assert y['value']!=z['value']
        w=0 if y['correct']else 1
        options.append(((abs(p1-p2),abs(t1-t2),stable('neighbor-choice',r,i,j)),dict(
            source=p['source'],question=p['question'],root=p['root'],style='natural_final',parent_style=p['style'],family=p['family'],
            variant=p['variant'],winner=w,gold=p['gold'],claims=[y['value'],z['value']],candidates=[y['verbatim'],z['verbatim']],
            response_keys=[i,j],parent_view=r)))
    return min(options,key=lambda v:v[0])[1] if options else None,dict(parsed=len(live),true=sum(v['correct'] for n,v in live),options=len(options))
def balance(pack):
    """One per root, balance signs exactly and diversify families by round-robin.
    A full pair of orientations is always kept. A sign stratum with no peer is left out.
    """
    groups=defaultdict(list)
    bylen=defaultdict(list)
    for k,v in pack.items():bylen[longwin(v)].append(k)
    def choose_each(keys,tag):
        fam=defaultdict(list)
        for k in keys:fam[pack[k]['family']].append(k)
        return [k for _,_,k in sorted((i,stable('neighbor-family',tag,i,f),k)for f,l in fam.items()
                for i,k in enumerate(sorted(l,key=lambda t:stable('neighbor-length',t))))]
    equals=choose_each(bylen['equal'],'equal')[:72]
    lim=min(len(bylen['short']),len(bylen['long']),(72-len(equals))//2)
    chosen=equals+choose_each(bylen['short'],'short')[:lim]+choose_each(bylen['long'],'long')[:lim]
    selected={}
    # Alternate the positive slot in hash order, with no dependence on output order.
    for j,k in enumerate(sorted(chosen,key=lambda t:stable('neighbor-swap',t))):
        z=pack[k].copy()
        if z['winner']!=j%2:
            for name in ('candidates','claims','response_keys'):z[name]=z[name][::-1]
            z['winner']=1-z['winner']
        assert z['gold']==z['claims'][z['winner']]
        selected[stable('neighbor',k)]=z
    return selected
def derive(ui,program,rows):
    src,ids=sampler_inputs(ui,program)
    assert set(rows)==set(src)
    for k,v in rows.items():
        assert v['temperature']==1.0 and v['seed']==src[k]['seed']and v['layout']==src[k]['sha']and v['cap']==LIMIT
    data={};stats={};seen=set()
    for k,ks in ids.items():
        v=program[k]
        picked,cnt=candidate_pair(ui,v,k,ks,rows)
        if picked:
            assert v['source'] not in seen
            seen.add(v['source']);data[k]=picked
        stats[k]=cnt
    keep=balance(data)
    types=Counter(kind(x['family'])for x in keep.values())
    exposure=Counter(longwin(v)for v in keep.values())
    assert exposure['long']==exposure['short']
    assert len({v['source']for v in keep.values()})==len(keep)
    return keep,dict(n_samples=len(rows),roots=len(ids),t1=1.0,n_prior_to_matching=len(data),
        n_selected=len(keep),by_kind=types,by_length=exposure,by_family=Counter(x['family']for x in keep.values()),
        equal_first_pass_instruction=th(SAMPLER),per_view=stats,pass_supply=36<=len(keep)<=72 and set(types)==set(TAX))
def compile_bindings():
    hidden_cpu()
    program=read(HROOT/'program.json');ui=layout.Interface(layout.load_tokenizer(MODEL))
    sr,keys=sampler_inputs(ui,program)
    # No actual sampling at compile time.
    a=Counter(program[k]['family']for k in keys)
    assert len(a)==12 and set(a.values())=={24}
    write(HROOT/'near-inputs.json',sr);write(HROOT/'near-index.json',keys)
    receipt=dict(raw_model_only=True,fit_lease_required=True,root_n=SOURCES,K=K,max_output=LIMIT,temperature=1.,
        total_predeclared_samples=len(sr),by_family=a,selection='min absolute length gap, no free assertions, <=1 per parent, 36..72 total; no refill',
        blinded_input=hashfile(HROOT/'near-inputs.json'),join_key=hashfile(HROOT/'near-index.json'),largest=max(len(x['ids'])for x in sr.values())+LIMIT,
        instruction=SAMPLER,script=hashfile(Path(__file__)),generated=0)
    write(CHECK/'near-design.json',receipt)
    print(receipt['blinded_input'],receipt['total_predeclared_samples'],receipt['largest'])
if __name__=='__main__':compile_bindings()
