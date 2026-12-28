"""Training tensors are restricted to the micro or Fit split. Gold claims, never gold score digits."""
from base import *
import re,math
import jobs,layout,solver,truth
def comparison_prefix(q,answers,reference):
    assert reference==truth.parse(q)['value']
    a,b=[truth.claim(q,t)[1]for t in answers]
    return exact_prefix((a,b),reference)
def exact_prefix(claims,reference):
    assert len(claims)==2 and len(set(claims))==2 and reference in claims
    assert all(re.fullmatch(r'[A-Za-z0-9]+',v)for v in claims)
    a,b=claims;status=lambda x:'match'if x==reference else 'mismatch'
    return f'A claims {a}; B claims {b}.\nReference is {reference}; A is {status(a)}; B is {status(b)}.\n'
def compact_layout(t):
    assert layout.signature(t['ids'],t['mask'])==t['sha']
    return {k:t[k]for k in ('ids','mask','sha')}
def program_template(ui,k,r,is_near=False):
    y=r['gold']
    assert truth.parse(r['question'])['value']==y
    orders=[]
    for j,(_,x)in enumerate(jobs.paired(ui,k,'teacher',B,r['question'],r['candidates'],ui.enc('Reference: '+y))):
        ab=r['claims'][::1-2*j]
        body=exact_prefix(ab,y)
        if not is_near:assert body==comparison_prefix(r['question'],r['candidates'][::1-2*j],y)
        assert ab[r['winner']^j]==y
        teacher=ui.enc(body);a=ui.enc('Score A: ');tail=ui.enc('\nScore B: ')
        assert ui.decode(teacher)==body and body.count('\n')==2 and 'Score' not in body
        for digit in range(6):
            seq=teacher+a+[15+digit]+tail+[15]
            assert ui.decode(seq)==body+f'Score A: {digit}\nScore B: 0'
            assert ui.coordinates('B',seq)==(len(teacher)+len(a),len(seq)-1)
        assert len(x['ids'])+len(seq)<=8192
        orders.append(dict(**compact_layout(x),body=teacher,mark=a,next_mark=tail))
    return dict(key=k,winner=r['winner'],orders=orders,source=r['source'],style=r['style'],family=r['family'])
def human_tape(ui,layout0,generated):
    vals=generated['ids'];raw=ui.decode(eosfree(vals));coord=ui.coordinates('B',vals)
    if coord is None:return None,'invalid'
    j=raw.index('Score A:')
    idx=next((ix for ix in range(coord[0],-1,-1)if ui.decode(vals[:ix])==raw[:j]),None)
    if not idx:return None,'body'
    text=ui.decode(vals[:idx]).strip();n=len([s for s in text.splitlines()if s.strip()])
    if not text or n>3 or contaminated(text):return None,'style'
    if any(x in ui.special for x in vals[:coord[1]]):return None,'special'
    return dict(**compact_layout(layout0),suffix=vals[:coord[1]],coords=list(coord),length=idx),'ok'
def contaminated(t):
    return bool(re.search(r'(?i)\b[AB]\s+claims\b.*?\b[AB]\s+claims\b|\breference is\s+[^;\n]+;\s*[AB] is\b|\b[AB] is (?:a )?(?:mis)?match\b',t))
def sequence(t,target):
    assert target
    return {**compact_layout(t),'target':target}
def dialogue(r):
    x=r['prefix']
    return dict(ids=x,mask=[1]*len(x),sha=layout.signature(x,[1]*len(x)),target=r['target'])
def natural_focus(note):
    return note['kind']=='Focus'and note['eos']and note['reason']=='ok'and len(note['ids'])>1
def make_human(ui,k,v,tq,tb,seq,block,generated):
    if not natural_focus(block):return None,'focus'
    orders=[]
    for j in (0,1):
        entry,reason=human_tape(ui,tb[j],generated[j])
        if entry is None:return None,reason
        orders.append(entry)
    return dict(key=k,winner=v['winner'],orders=orders,focus=sequence(tq,eosfree(seq))), 'ok'
def solve_check(ui,q,ids):
    block=layout.terminal(ui,ids);text=ui.decode(eosfree(ids))
    result=solver.assess(q,text,block)
    return result
def micro(ui,notes):
    _,_,train,people=jobs.corpus()
    seen=read(D/'PERMANENT_EXCLUSIONS.json')
    a,b=jobs.load_inputs(Q),jobs.load_inputs(B)
    u=read(D/'seals/blind-index.json');v=read(D/'seals/pair-index.json')
    ppl={};reasons={};solves={};proof={};standard={}
    for key,row in people.items():
        qi=jobs.qid(key);bi=[jobs.bid(key,'human',j)for j in range(2)]
        h,why=make_human(ui,key,row,a[qi],[b[o]for o in bi],u[qi]['row']['ids'],notes[key],[v[o]['row']for o in bi])
        reasons[key]=why
        if h:ppl[key]=h
    for key,row in train.items():
        qi=jobs.qid(key);ids=u[qi]['row']['ids']
        vld=solve_check(ui,row['question'],ids)
        proof[key]=vld
        if vld['checked']:solves[key]=sequence(a[qi],ids)
        standard[key]=program_template(ui,key,row)
    seenprog=set(train)&set(seen['program_views']);assert len(seenprog)==96 and len(standard)==96
    assert len(set(train)&set(read(PRIV/'witness-program.json')))==0
    bysource=defaultdict(list)
    for k,z in train.items():bysource[z['source']].append(k)
    assert len(bysource)==48 and all(len(y)==2 for y in bysource.values())
    # Never filter program BT/claim rows for failure of greedy trace, position, reversal or native score.
    ps=sorted(bysource,key=lambda s:order('shuffle-micro',s))
    dialogs=read(PRIV/'general.json')
    anchors={i:dialogue(x) for i,x in dialogs.items()}
    def seq(keys,salt):
        f=sorted(keys,key=lambda k:order('micro-order',salt,k))
        ensure(f,'empty training stream '+salt)
        return [f[i%len(f)] for i in range(48)]
    hs,gs=seq(ppl,'h'),seq(anchors,'g')
    ce=sorted(solves,key=lambda k:order('solve',k));ensure(len(ce)>0,'no independently verified first-step CE')
    # Each eligible solve once or an exactly declared uniform cycle if fewer than 48, no fit using D1 data.
    if len(ce)<48:cs=[[ce[i%len(ce)]]for i in range(48)]
    else:cs=[ce[j::48] for j in range(48)]
    steps=[dict(human=hs[i],dialogue=gs[i],source=k,program=sorted(bysource[k]),solve=cs[i],compare_order=(i%2)) for i,k in enumerate(ps)]
    plan=dict(steps=steps,people=ppl,anchors=anchors,solves=solves,program=standard)
    path=D/'training/package.json';write(path,plan)
    receipt=dict(protocol=pin(),package=hashfile(path),steps=48,sources=len(bysource),program=len(standard),
         labels=192,perfect_prefix=True,by_style=Counter(x['style']for x in train.values()),
         human=Counter(reasons.values()),human_uses=Counter(hs),ce=Counter(x['reason']for x in proof.values()),solver_uses=Counter(k for z in cs for k in z),
         dialogue_uses=Counter(gs),exclusion=hashfile(D/'PERMANENT_EXCLUSIONS.json'))
    write(D/'seals/training.json',receipt)
    write(D/'signals/train.json',{k:receipt[k]for k in ('protocol','package','steps')})
    write(D/'private/selection.json',dict(micro_only=True,human=reasons,program=proof))
    return receipt
