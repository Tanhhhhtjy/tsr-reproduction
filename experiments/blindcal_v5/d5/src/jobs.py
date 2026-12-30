"""D5 private question -> sealed token block -> paired comparison. Worker sees no rows of the evaluation key."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from layout import Interface,load_tokenizer,signature,PROMPTS,terminal
import native,coordinates,layout
def interface():return Interface(load_tokenizer(MODEL))
def render(x,m,slots,ref=None):
    ensure(sum(m)>0 and len(x)==len(m) and m[-1]==1)
    return dict(ids=x,mask=m,sha=signature(x,m),slots=slots,ref_digest=idh(ref) if ref is not None else None,seed=None)
def corpus():
    return tuple(read(PRIV/(x+'.json'))for x in ('witness-program','witness-human','discard-program','discard-human'))
def qid(k,st=Q):return job_id(k,st,'Q')
def bid(k,arm,j,st=B):return job_id(k,arm+'-'+st,j)
def get_queries(post=False):
    held,human,train,prefs=corpus()
    return [{k:t['question']for k,t in a.items()}for a in ([human,held] if post else [human,held,train,prefs])]
def question_rows(ui,post=False):
    phase=T if post else Q
    groups=[]
    for subset in get_queries(post):
        g={}
        for k,qtext in subset.items():
            x,m,sl=ui.question(qtext)
            item=render(x,m,sl)
            coordinates.check_blind(ui,item,qtext,0,k)
            g[k]=(qid(k,phase),item)
        groups.append([g])
    return groups
def cid(answer,phase=C):
    return job_id(th(answer),phase,'C')
def participants(post=False):
    w,h,train,people=corpus()
    return (w if post else {},{**h,**people})
def review_note(k,notes,people):
    # The paired non-degradation probe explicitly tests B_open on all 48 HS2 questions, at both endpoints.
    if k in people:return dict(kind='none',ids=[])
    return notes[k]
def extract_map(notes,post):
    w,h=participants(post);people=corpus()[3]
    inputs={}
    for k,t in {**w,**h}.items():
        if review_note(k,notes,people)['kind']!='Reference':continue
        for y in t['candidates']:
            code=cid(y,V if post else C)
            ensure(inputs.setdefault(code,y)==y)
    assert len(inputs)==len(set(y for k,t in {**w,**h}.items()if review_note(k,notes,people)['kind']=='Reference'for y in t['candidates']))
    return inputs
def extractor_rows(ui,notes,post=False):
    g={}
    for code,a in extract_map(notes,post).items():
        item=render(*ui.extract(a));coordinates.check_extract(ui,item,a)
        g[code]=(code,item)
    return [[g]] if g else []
def paired(ui,k,arm,st,q,aa,block,claims=None):
    objective=block['kind']=='Reference'
    assert objective==(claims is not None)
    ref=block['value_ids'] if objective else []
    items=[]
    for j in (0,1):
        ans=aa[::1-2*j]; vals=claims[::1-2*j]if objective else None
        x,m,t=ui.review(q,ref,*ans,vals)
        rec=render(x,m,t,ref);rec['kind']='B_obj'if objective else 'B_open'
        coordinates.check_B(ui,rec,q,ref,*ans,vals)
        items.append((bid(k,arm,j,st),rec))
    a,b=[t[1]for t in items]
    ensure([(s,w)for s,_,w in a['slots']]==[(s,w)for s,_,w in b['slots']])
    ensure(len(a['ids'])==len(b['ids'])and sum(a['mask'])==sum(b['mask']))
    for i,j in ([(0,0),(1,2),(2,1),(3,4),(4,3)]if objective else[(0,0),(1,2),(2,1)]):
        s,n,w=a['slots'][i];u,v,l=b['slots'][j]
        ensure(n==v and w==l and all(a[name][s:s+w]==b[name][u:u+l] for name in ('ids','mask')))
    return items
def reviews(ui,notes,cached,post=False):
    stage=U if post else B
    w,h=participants(post);people=corpus()[3];lanes=defaultdict(dict)
    assert set(cached)==set(extract_map(notes,post))
    for k,t in {**w,**h}.items():
        arm='native'if k in w else 'human'
        block=review_note(k,notes,people)
        obj=block['kind']=='Reference'
        claims=[cached[cid(y,V if post else C)]['ids']for y in t['candidates']]if obj else None
        for j,pair in enumerate(paired(ui,k,arm,stage,t['question'],t['candidates'],block,claims)):
            lanes[obj,arm][k,j]=pair
    return [[g]for g in lanes.values()]
def capacity(stage,t):
    return 384 if stage in (Q,T)else 64 if stage in (C,V)else layout.LIMITS[t['kind']]
def chunk_keys(keys,data,cap,limit):
    batch=[]
    for k in sorted(keys,key=lambda key:(len(data[key][1]['ids']),order('chunk',key))):
        n=len(data[k][1]['ids'])+cap
        ensure(n<=4096,n)
        if batch and (len(batch)>=limit or n*(len(batch)+1)>13568):
            yield batch;batch=[]
        batch.append(k)
    if batch:yield batch
def batches(st,groups):
    # Matching arms and paired pre/post controls have exactly the same batch mates.
    for group in groups:
        cap=capacity(st,next(iter(group[0].values()))[1])
        assert all(g.keys()==group[0].keys()for g in group)
        for keys in chunk_keys(list(group[0]),group[0],cap,16):
            for g in group:
                batch=[g[k]for k in keys]
                assert [len(t[1]['ids'])for t in batch]==[len(group[0][k][1]['ids'])for k in keys]
                coordinates.check_rope(batch,cap)
                yield batch
def dump(st,items):
    root=stage_dir(st);root.mkdir(exist_ok=True)
    record={};lengths=[];total=[]
    package=input_pin()
    for ch in batches(st,items):
        cap=capacity(st,ch[0][1]);assert all(capacity(st,t)==cap for _,t in ch)
        gid=order(st,[k for k,v in ch])
        n=max(len(v['ids']) for k,v in ch);lengths.append(n)
        p=root/(gid+'.json')
        write(p,dict(protocol=package,route=st,cap=cap,items=ch))
        record[gid]=dict(sha=hashfile(p),n=len(ch),longest=n,cap=cap,keys=[k for k,v in ch])
        total+=[k for k,t in ch]
    ensure(len(total)==len(set(total)) and (NREQ[st] is None or len(total)==NREQ[st]))
    write(root/'manifest.json',dict(protocol=package,stage=st,batches=record))
    return dict(manifest=hashfile(root/'manifest.json'),batches=len(record),n=len(total),
                max_physical=max(lengths,default=0),max_with_cap=max((v['longest']+v['cap'] for v in record.values()),default=0),caps=sorted({v['cap'] for v in record.values()}))
def authorize(st):
    root=stage_dir(st);manifest=read(root/'manifest.json')
    bysize=sorted(manifest['batches'],key=lambda k:(-manifest['batches'][k]['longest'],k))
    orderings=[bysize[i::2]+bysize[1-i::2][::-1]for i in (0,1)]
    ensure(all(len(o)==len(set(o))==len(bysize) for o in orderings))
    write(D/'signals'/(st+'.json'),dict(protocol=pin(),manifest=hashfile(root/'manifest.json'),orders=orderings))
def load_inputs(st):
    folder=stage_dir(st);doc=read(folder/'manifest.json')
    out={}
    for k,a in doc['batches'].items():
        f=folder/(k+'.json')
        assert hashfile(f)==a['sha']
        items=read(f)['items']
        for o,t in items:
            assert o not in out and signature(t['ids'],t['mask'])==t['sha']
            out[o]=t
    assert len(out)==count(st)
    return out
if __name__=='__main__':
    clear_devices()
    stats=dump(Q,question_rows(interface()))
    save(D/'checks/first.json',stats);print(compact(stats))
