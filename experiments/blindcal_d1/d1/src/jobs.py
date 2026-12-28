"""D1 private question -> sealed token block -> paired comparison. Worker sees no rows of the evaluation key."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from layout import Interface,load_tokenizer,signature,PROMPTS,terminal
import native,coordinates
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
    return [{k:t['question']for k,t in a.items()}for a in ([human] if post else [human,held,train,prefs])]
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
def paired(ui,k,arm,st,q,aa,ref):
    items=[]
    for j in (0,1):
        x,m,t=ui.review(q,ref,*aa[::1-2*j])
        rec=render(x,m,t,ref)
        coordinates.check_B(ui,rec,q,ref,*aa[::1-2*j])
        items.append((bid(k,arm,j,st),rec))
    a,b=[t[1]for t in items]
    ensure([s for s,_,_ in a['slots']]==[s for s,_,_ in b['slots']])
    ensure(len(a['ids'])==len(b['ids'])and sum(a['mask'])==sum(b['mask']))
    for i in (1,2):
        s,n,w=a['slots'][i];u,v,_=b['slots'][3-i]
        ensure(n==v and a['ids'][s:s+n]==b['ids'][u:u+v])
    return items
def reviews(ui,notes,post=False):
    stage=U if post else B
    w,h,tr,people=corpus()
    groups=[]
    for cat in ('dual_front','rest'):
        if post and cat!='dual_front':continue
        arms=['control'] if post else ['native','control']
        group=[]
        for arm in arms:
            g={}
            for k,t in w.items():
                if (cat=='dual_front')!=(t['style']=='dual_front'):continue
                ref=notes[k]['ids']if arm=='native'else ui.enc('Reference: '+t['gold'])
                for j,it in enumerate(paired(ui,k,arm,stage,t['question'],t['candidates'],ref)):g[k,j]=it
            group.append(g)
        if not post:
            for k,r in group[0].items():
                s,a,b=r[1]['slots'][0];v=group[1][k][1]
                ensure(r[1]['slots'][1:]==v['slots'][1:])
                for f in ['mask','ids']:
                    ensure(r[1][f][:s]+r[1][f][s+b:]==v[f][:s]+v[f][s+b:])
        groups.append(group)
    for dataset in ([h] if post else [h,people]):
        g={}
        for k,t in dataset.items():
            ref=notes[k]['ids']
            for j,it in enumerate(paired(ui,k,'human',stage,t['question'],t['candidates'],ref)):g[k,j]=it
        groups.append([g])
    return groups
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
    cap=256 if st in (Q,T) else 224
    for group in groups:
        assert all(g.keys()==group[0].keys()for g in group)
        for keys in chunk_keys(list(group[0]),group[0],cap,8 if st in(Q,T)else 6):
            for g in group:
                batch=[g[k]for k in keys]
                assert [len(t[1]['ids'])for t in batch]==[len(group[0][k][1]['ids'])for k in keys]
                coordinates.check_rope(batch,cap)
                yield batch
def dump(st,items):
    root=stage_dir(st);root.mkdir(exist_ok=True)
    cap=224 if st in (B,U) else 256
    record={};lengths=[];total=[]
    package=input_pin()
    for ch in batches(st,items):
        gid=order(st,[k for k,v in ch])
        n=max(len(v['ids']) for k,v in ch);lengths.append(n)
        p=root/(gid+'.json')
        write(p,dict(protocol=package,route=st,cap=cap,items=ch))
        record[gid]=dict(sha=hashfile(p),n=len(ch),longest=n,keys=[k for k,v in ch])
        total+=[k for k,t in ch]
    ensure(len(total)==len(set(total))==NREQ[st])
    write(root/'manifest.json',dict(protocol=package,stage=st,batches=record))
    return dict(manifest=hashfile(root/'manifest.json'),batches=len(record),n=NREQ[st],
                max_physical=max(lengths),max_with_cap=max(lengths)+cap,cap=cap)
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
    assert len(out)==NREQ[st]
    return out
if __name__=='__main__':
    clear_devices()
    stats=dump(Q,question_rows(interface()))
    save(D/'checks/first.json',stats);print(compact(stats))
