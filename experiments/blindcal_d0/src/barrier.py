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
        ensure(res['protocol']==proto and res['binding']==input_pin() and res['adapter']is False)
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
    ensure(len(index)==NREQ[st])
    write(D/'seals'/(st+'-index.json'),index)
    receipt=dict(utc=utc(),wall=time.time(),stage=st,requests=len(index),manifest=hashfile(p),lanes=counts,
        tokens=tokens,caps=caps,receipts=bybatch,protocol=proto,index=hashfile(D/'seals'/(st+'-index.json')))
    write(D/'seals'/(st+'.json'),receipt)
    print(compact({k:v for k,v in receipt.items()if k!='receipts'}))
def arm(st):
    clear_devices();verify_pin()
    ensure(st in STAGES)
    collect(st,pin())
    if st!=S:return
    # Freeze both first-pass generations before ever opening any program candidates or solutions here.
    for u in (Q,S):
        meta=read(D/'seals'/(u+'.json'))
        ensure(meta['index']==hashfile(D/'seals'/(u+'-index.json')) and meta['requests']==NREQ[u])
    write(D/'seals/before-comparison.json',dict(utc=utc(),protocol=pin(),wall=time.time(),
         completed={u:hashfile(D/'seals'/(u+'.json'))for u in (Q,S)}))
    ensure(not (D/'inputs'/B).exists())
    from jobs import interface,materialize,dump,authorize
    from layout import terminal
    blind=read(D/'seals'/(Q+'-index.json'))
    program=read(PRIV/'program.json')
    ui=interface();blocks={}
    for k in program:
        tape=blind[job_id(k,'q',0)]['row']['ids']
        note=terminal(ui,tape)
        if note['ids']:ensure(note['ids']==tape[note['start']:note['end']])
        ensure(len(note['ids'])<=128)
        blocks[k]=note
    write(D/'seals/native-blocks.json',blocks)
    ab=materialize(ui,program,blocks)
    stats=dump(B,ab)
    ensure(stats['batches']==128)
    write(D/'seals/pair-layout.json',dict(utc=utc(),wall=time.time(),blind_seal=hashfile(D/'seals/before-comparison.json'),
          block_digest=hashfile(D/'seals/native-blocks.json'),metadata=stats))
    authorize(B)
    print(compact(stats))
if __name__=='__main__':arm(sys.argv[1])
