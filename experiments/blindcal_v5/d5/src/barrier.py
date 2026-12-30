"""Seal all outputs at each barrier, in particular *before* constructing any second-step request."""
import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def collect(st,proto):
    root=stage_dir(st);p=root/'manifest.json';manifest=read(p)
    signed=read(D/'signals'/(st+'.json'))
    ensure(signed['manifest']==hashfile(p) and signed['protocol']==proto)
    ensure(manifest['protocol']==input_pin() and manifest['stage']==st)
    bybatch={};index={};counts=Counter();tokens=0;caps=0
    for key,z in manifest['batches'].items():
        rp=D/'raw'/st/key/'receipt.json'
        res=read(rp)
        ensure(res['input']==z['sha']==hashfile(root/(key+'.json')))
        ensure(res['protocol']==proto and res['binding']==input_pin() and res['adapter']==(st in (T,V,U)))
        if st in (T,V,U):
            ensure(res['adapter_digest']==read(D/'training'/('done-'+str(res['rank'])+'.json'))['final'])
        else:ensure(res['adapter_digest']is None)
        ensure(res['batch']==key and res['stage']==st and res['uuid']==UIDS[res['rank']])
        ensure(sorted(res['rows'])==sorted(z['keys']))
        for k,row in res['rows'].items():
            ensure(k not in index and 0<len(row['ids'])<=row['cap'])
            ensure(row['stop']==('EOS'if row['ids'][-1]in END else 'CAP'))
            ensure(row['stop']=='EOS'or len(row['ids'])==row['cap'])
            ensure((rp.parent/(k+'.safetensors')).stat().st_size>len(row['ids'])*152064)
            index[k]=dict(batch=key,row=row)
            tokens+=len(row['ids']);caps+=row['stop']=='CAP'
            counts[res['rank']]+=1
        bybatch[key]=hashfile(rp)
    ensure(len(index)==count(st))
    write(D/'seals'/(st+'-index.json'),index)
    receipt=dict(utc=utc(),wall=time.time(),stage=st,requests=len(index),manifest=hashfile(p),lanes=counts,
        tokens=tokens,caps=caps,receipts=bybatch,protocol=proto,index=hashfile(D/'seals'/(st+'-index.json')))
    write(D/'seals'/(st+'.json'),receipt)
    print(compact({k:v for k,v in receipt.items()if k!='receipts'}))
def point(st):
    clear_devices();verify_pin()
    if st!='update':collect(st,pin())
    import jobs,coordinates,layout,gates
    ui=jobs.interface()
    if st in (B,U) and gates.after_pair(ui,st):return
    if st==U:return
    if st in (Q,T):
        post=st==T
        write(D/'seals'/('before-'+(U if post else B)+'.json'),dict(protocol=pin(),first=hashfile(D/'seals'/(st+'.json')),utc=utc()))
        data=read(D/'seals'/(st+'-index.json'))
        blocks={}
        for subset in jobs.get_queries(post):
            for k in subset:
                ids=data[jobs.qid(k,st)]['row']['ids']
                z=layout.note(ui,ids)
                ensure(z['ids']==coordinates.independently_extract(ui,ids),'terminal copy mismatch')
                blocks[k]=z
        write(D/'seals'/(st+'-notes.json'),blocks)
        if gates.after_q(blocks,st):return
        target=V if post else C
        groups=jobs.extractor_rows(ui,blocks,post)
        meta=jobs.dump(target,groups);jobs.authorize(target)
    elif st in (C,V):
        post=st==V
        blocks=read(D/'seals'/((T if post else Q)+'-notes.json'))
        cache={k:layout.take_claim(ui,z['row']['ids'])for k,z in read(D/'seals'/(st+'-index.json')).items()}
        write(D/'seals'/(st+'-values.json'),cache)
        if post and gates.after_c():return
        target=U if post else B
        groups=jobs.reviews(ui,blocks,cache,post)
        meta=jobs.dump(target,groups);jobs.authorize(target)
    elif st==B:
        import templates
        meta=templates.micro(ui,read(D/'seals'/(Q+'-notes.json')))
        print('shared training plan',compact({k:v for k,v in meta.items() if 'uses' not in k}),flush=True)
        return
    else:
        assert st=='update'
        a,b=[read(D/'training'/('done-'+str(rank)+'.json'))for rank in (0,1)]
        assert a['init']==b['init'] and a['final']==b['final']and a['steps']==b['steps']==48
        assert a['final']!=a['init']
        meta=jobs.dump(T,jobs.question_rows(ui,True));jobs.authorize(T)
    print('inputs',compact(meta))
if __name__=='__main__':point(sys.argv[1])
