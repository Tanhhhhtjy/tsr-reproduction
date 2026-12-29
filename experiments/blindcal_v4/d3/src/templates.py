"""Training tensors are restricted to the micro or Fit split. Gold claims, never gold score digits."""
from base import *
import re,math
import jobs,layout,solver,truth
def exact_prefix(claims,reference):
    # This function is only used for labeled program CE in the disposable partition.
    assert len(set(claims))==2 and reference in claims and all(re.fullmatch(r'[A-Za-z0-9]+',v) for v in claims)
    correct=claims.index(reference)
    return ['Verdict: A is match; B is mismatch.\n','Verdict: A is mismatch; B is match.\n'][correct]
def claim_body(response,value,pos):
    if pos is None:
        assert not re.search(r'I select the (first|second) option',response)
        detail='direct'
    else:
        m=re.search(r'options in order are (\w+) and (\w+)\.',response)
        assert m and pos in ('first','second') and m[(1 if pos=='first' else 2)]==value
        detail=f'1st={m[1]}, 2nd={m[2]}; Selected: {pos}'
    return f'Listed: {detail}\nClaim: {value}'
def c_row(ui,t,v,p):
    x=jobs.render(*ui.extract(t));body=claim_body(t,v,p)
    ids=ui.enc(body)+[151645];a=layout.take_claim(ui,ids)
    assert a['valid'] and a['formatted'] and a['value']==v and len(ids)<=64 and ui.decode(ids[:-1])==body
    return {**compact_layout(x),'target':ids,'value_ids':a['ids'],'candidate_sha':th(t)}
def compact_layout(t):
    assert layout.signature(t['ids'],t['mask'])==t['sha']
    return {k:t[k]for k in ('ids','mask','sha')}
def program_template(ui,k,r,is_near=False):
    y=r['gold']
    assert truth.parse(r['question'])['value']==y
    pos=r.get('positions',[None,None])
    if not is_near:
        assert [(r['style'],u,v) for u,v in zip(r['claims'],pos)]==[truth.claim(r['question'],t)for t in r['candidates']]
    claims=[c_row(ui,t,v,p) for t,v,p in zip(r['candidates'],r['claims'],pos)]
    orders=[]
    for j,(_,x) in enumerate(jobs.paired(ui,k,'teacher',B,r['question'],r['candidates'],layout.key_note(ui,y),[a['value_ids']for a in claims])):
        ab=r['claims'][::1-2*j]
        body=exact_prefix(ab,y)
        assert ab[r['winner']^j]==y
        teacher=ui.enc(body);a=ui.enc('Score A: ');tail=ui.enc('\nScore B: ')
        assert ui.decode(teacher)==body and body.count('\n')==1 and 'Score' not in body
        for digit in range(6):
            seq=teacher+a+[15+digit]+tail+[15]
            assert ui.decode(seq)==body+f'Score A: {digit}\nScore B: 0'
            assert ui.coordinates('B',seq)==(len(teacher)+len(a),len(seq)-1)
        assert len(x['ids'])+len(seq)<=8192
        orders.append(dict(**compact_layout(x),body=teacher,mark=a,next_mark=tail))
    return dict(key=k,winner=r['winner'],orders=orders,extract=claims,source=r['source'],style=r['style'],family=r['family'])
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
    return bool(re.search(r'(?i)\b(?:claim|claims|reference|verdict|match|mismatch|listed|selected)\s*:|\b(?:[ab]\s+claims|[ab] is (?:a )?(?:mis)?match|reference is|extracted claim|authoritative reference)\b',t))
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
def q_anchor(note,gold):
    return note['kind']=='Reference' and note['eos'] and note['value']==gold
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
    write(D/'seals/native.json',dict(count=len(ppl),reason=Counter(reasons.values()),views=reasons))
    import gates
    if gates.stopif({'native>=44':len(ppl)>=44}):return dict(native=len(ppl))
    for key,row in train.items():
        qi=jobs.qid(key);ids=u[qi]['row']['ids']
        ok=q_anchor(notes[key],row['gold'])
        vld=dict(checked=ok,reason='q_obj_kl' if ok else 'invalid_or_wrong')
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
    qa=sorted(solves,key=lambda k:order('q-anchors',k))
    ensure(qa,'No suitable natural Q anchors')
    cs=[qa[i::48]for i in range(48)]
    assert sorted(sum(cs,[]))==sorted(solves)
    steps=[dict(human=hs[i],dialogue=gs[i],source=k,program=sorted(bysource[k]),solve=cs[i],q_scale=48/len(solves),compare_order=(i%2)) for i,k in enumerate(ps)]
    for block in steps:
        keys=sorted(set(c['candidate_sha']for k in block['program']for c in standard[k]['extract']))
        assert len(keys)==2
        block['extract']=keys
    plan=dict(steps=steps,people=ppl,anchors=anchors,solves=solves,program=standard)
    path=D/'training/package.json';write(path,plan)
    receipt=dict(protocol=pin(),package=hashfile(path),steps=48,sources=len(bysource),program=len(standard),
         labels=192,unique_C_labels=96,perfect_prefix=True,by_style=Counter(x['style']for x in train.values()),
         human=Counter(reasons.values()),human_uses=Counter(hs),q_obj_kl=Counter(x['reason']for x in proof.values()),solver_uses=Counter(k for z in cs for k in z),
         dialogue_uses=Counter(gs),exclusion=hashfile(D/'PERMANENT_EXCLUSIONS.json'))
    write(D/'seals/training.json',receipt)
    write(D/'signals/train.json',{k:receipt[k]for k in ('protocol','package','steps')})
    write(D/'private/selection.json',dict(micro_only=True,human=reasons,program=proof))
    return receipt
