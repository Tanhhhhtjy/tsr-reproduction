"""Training-side render. The model job has no answer key, split, human record or solver field."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from layout import Interface,load_tokenizer,signature,PROMPTS,terminal
import native
def interface():return Interface(load_tokenizer(MODEL))
def render(x,m,slots,ref=None,rng=None):
    ensure(sum(m)>0 and len(x)==len(m) and m[-1]==1)
    return dict(ids=x,mask=m,sha=signature(x,m),slots=slots,ref_digest=idh(ref) if ref is not None else None,seed=rng)
def blind(ui,qtext,eligible_ids):
    """The only variable component of the first-step chat is the original question."""
    g,s={},{}
    for k,t in qtext.items():
        x,m,sl=ui.question(t)
        ensure(not sl and all(m))
        ensure(ui.decode(x)==ui.chat(PROMPTS['Q'],t))
        g[job_id(k,'q',0)]=render(x,m,sl)
        if k in eligible_ids:
            for z in range(1,4):
                s[job_id(k,'q',z)]=render(x,m,sl,rng=make_seed(k,z))
    ensure(len(g)==224 and len(s)==len({t['seed']for t in s.values()})==576)
    return {Q:g,S:s}
def blind_indices(program_ids,human_ids):
    return {job_id(k,'q',j):[k,j]for k in [*program_ids,*human_ids]for j in (range(4)if k in program_ids else [0])}
def pair_indices(program_ids):
    return {job_id(k,condition,swap):[k,condition,swap] for k in program_ids for condition in ('native','control')for swap in (0,1)}
def materialize(ui,program,blocks):
    groups=[{},{}]
    for k,r in program.items():
        q=r['question'];ab=r['candidates']
        for i,(a,u)in enumerate([('native',blocks[k]['ids']),('control',ui.enc('Reference: '+r['gold']))]):
            for j in (0,1):
                x,m,sl=ui.review(q,u,ab[j],ab[1-j])
                groups[i][k,j]=(job_id(k,a,j),render(x,m,sl,u))
    return groups
def arrange(st,items):
    cap=256 if st in (Q,S)else 224
    if st==B:
        # Both arms have the same batch mates, left padding, and lane for each corresponding row.
        p=sorted(items[0],key=lambda k:(len(items[0][k][1]['ids']),order('b-batch',*k)))
        chunks=[[arm[k] for k in p[s:s+6]]for s in range(0,len(p),6)for arm in items]
        ensure(all(tuple(len(row[1]['ids'])for row in a)==tuple(len(row[1]['ids'])for row in b)for a,b in zip(chunks[::2],chunks[1::2])))
    else:
        z=sorted(items.items(),key=lambda kv:(len(kv[1]['ids']),kv[0]))
        chunks=[z[j:j+8]for j in range(0,len(z),8)]
    ensure(sum(map(len,chunks))==len(set(k for ch in chunks for k,v in ch))==NREQ[st])
    for ch in chunks:
        n=max(len(v['ids']) for k,v in ch)+cap
        ensure(n<=4096 and n*len(ch)<=13568,(st,n,len(ch)))
    return chunks
def dump(st,items):
    root=stage_dir(st);root.mkdir(exist_ok=True)
    cap=224 if st==B else 256
    record={};lengths=[]
    package=input_pin()
    for ch in arrange(st,items):
        gid=order(st,[k for k,v in ch])
        n=max(len(v['ids']) for k,v in ch);lengths.append(n)
        p=root/(gid+'.json')
        write(p,dict(protocol=package,route=st,cap=cap,items=ch))
        record[gid]=dict(sha=hashfile(p),n=len(ch),longest=n,keys=[k for k,v in ch])
    write(root/'manifest.json',dict(protocol=package,stage=st,batches=record))
    return dict(manifest=hashfile(root/'manifest.json'),batches=len(record),n=NREQ[st],
                max_physical=max(lengths),max_with_cap=max(lengths)+cap,cap=cap)
def authorize(st):
    root=stage_dir(st);manifest=read(root/'manifest.json')
    bysize=sorted(manifest['batches'],key=lambda k:(-manifest['batches'][k]['longest'],k))
    # Two balanced shards, followed by atomic tail stealing, preserving all batch membership.
    orderings=[bysize[i::2]+bysize[1-i::2][::-1]for i in (0,1)]
    ensure(all(len(o)==len(set(o))==len(bysize) for o in orderings))
    write(D/'signals'/(st+'.json'),dict(protocol=pin(),manifest=hashfile(root/'manifest.json'),orders=orderings))
def first_stage():
    clear_devices()
    ui=interface()
    q=read(PRIV/'questions.json')
    # No candidate files or answer keys needed to assemble these two manifests.
    who=set(read(D/'PERMANENT_EXCLUSIONS.json')['program_views'])
    jobs=blind(ui,q,who)
    stats={s:dump(s,v) for s,v in jobs.items()}
    save(D/'checks/first.json',stats);print(compact(stats))
if __name__=='__main__':first_stage()
