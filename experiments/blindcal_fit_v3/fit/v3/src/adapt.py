from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
def port(text):
    return text.replace('from base import *\nfrom guard import *','from scope3 import *').replace('from base import *','from scope3 import *')
src=D/'src'
q=port((src/'handoff.py').read_text())
q=q.replace("CUDA_VISIBLE_DEVICES='',CUDA_DEVICE_ORDER", "CUDA_VISIBLE_DEVICES='',FIT_SEG=str(LEASE_NO),CUDA_DEVICE_ORDER").replace("forecast_min=[14,20]","forecast_min=[1,35]").replace('pin2=hashfile(D/\'protocol.json\')','pin2=protocol_digest()').replace("f=verify_pin()","f=verify_cache()").replace("f['inputs']['checks/assets.json']","f['assets']").replace("D/'checks/assets.json'", "D2/'checks/assets.json'")
q=q.replace("D/'records'/('rows-'", "D/'records'/('rows-'")
q=q.replace("if rem is not None and ix <48:rem+=max([x['eta_s']for x in progress],default=230.)","if rem is not None:rem=max(0.,rem)")
q=q.replace("gpu_hours=2*elapsed/3600,external_api=0,disposable_steps=ix,formal_steps=0","gpu_hours=2*elapsed/3600,formal_steps=0,remaining_lease_s=2090-elapsed")
q=q.replace("        for st,cmd in [(Q,b'Q'),(C,b'C'),(B,b'B'),('update',b'M'),(T,b'T'),(V,b'V'),(U,b'U')]:","""        outcome='CACHE_COMPLETE'
        for st,cmd in [('neighbors',b'N'),(Q,b'Q'),(C,b'C'),(B,b'B')]:
            if (RUN/'seals'/(st+'.json')).exists() and (RUN/'controls'/(st+'.json')).exists():continue
            if time.time()-grant['wall']>2015:
                outcome='SEGMENT_LIMIT';break""")
q=q.replace("            ensure((D/'signals'/((st if st!='update' else 'train')+'.json')).is_file())","""            path=RUN/'inputs'/st/'manifest.json'
            record=read(path)
            ensure(record['binding']==DPIN)
            write(D/'signals'/(st+'.json'),dict(manifest=hashfile(path),protocol=pin2,deadline=grant['wall']+2015))""")
q=q.replace("            with (D/'logs'/('barrier-'+st+'.log')).open('ab')as out:","""            if any(read(at(i,st))['limit'] for i in (0,1)) or time.time()-grant['wall']>2020:
                outcome='SEGMENT_LIMIT';break
            with (D/'logs'/('barrier-'+st+'.log')).open('ab')as out:""")
q=q.replace("str(HERE/'barrier.py')","str(HERE/'cache3.py')")
q=q.replace("            ensure(cpu.returncode==0,'CPU barrier failed '+st)","""            if cpu.returncode==20:
                outcome='BLOCKED_NEAR_SUPPLY';break
            if cpu.returncode!=0:
                outcome='TECHNICAL_CACHE_BARRIER';break
            write(RUN/'controls'/(st+'.json'),{'stage':st,'seal':hashfile(RUN/'seals'/(st+'.json')),'clock':local()})""")
q=q.replace("ret=dict(utc=utc(),lease=tag,requested=times","ret=dict(utc=utc(),lease=tag,outcome=outcome,requested=times")
q=q.replace("        observe(release,owner,grant[\"binding\"][\"job\"])","""        status('RETURN_WATCH',lease_result=outcome,resource_gpu_h=budget())
        post=observe(release,owner,grant["binding"]["job"])""")
q=q.replace("status('CPU_REPLAY_READY',grant=grant['wall'],returned=release,lease=tag,requests=total_calls())","""status(outcome,grant=grant['wall'],returned=release,lease=tag,full_handoff_check=bool(post['active'] and post['mem_available_ge_220']),resource_gpu_h=budget())""")
q=q.replace("if (b-start>120 and not Path('/proc',str(upstream_parent)).exists()and not confirmed) or b-start>1500","if b-start>1500")
(HERE_F/'handoff.py').write_text(q)
q=port((src/'resident.py').read_text())
q=q.replace("D/'inputs',D/'raw',work,sig,D/'records',D/'training'","D2/'src',RUN/'inputs',RUN/'raw',work,sig,D/'records',D/'training'")
q=q.replace("D/'checks/assets.json',D/'PERMANENT_EXCLUSIONS.json',D/'private/denied-canary'","D2/'checks/assets.json',D2/'PERMANENT_EXCLUSIONS.json',HROOT/'people.json'")
q=q.replace('    from infer import forward','    from native_sampling import sample')
q=q[:q.index("        for phase,request")] + """        cmd(b'1')
        import packed
        from flash_attn import flash_attn_varlen_func
        assert not torch.cuda.is_initialized()
        note('cpu-exit',cuda_initialized=False)
        return
""" +q[q.index('    ensure(len(sys.argv)==2)'):]
q=q[:q.index('    adapter_digest=None')]+"""    import packed
    while True:
        command=os.read(0,1)
        if command==b'X':break
        stage={b'N':'neighbors',b'Q':Q,b'C':C,b'B':B}[command]
        inp=RUN/'inputs'/stage;out=RUN/'raw'/stage
        g=read(sig/(stage+'.json'))
        ensure(g['protocol']==proto and g['manifest']==hashfile(inp/'manifest.json'))
        manifest=read(inp/'manifest.json')
        ensure(manifest['binding']==DPIN and manifest['stage']==stage)
        order=manifest['order'];todo=order[rank::2]+order[1-rank::2][::-1]
        total=0;beg=utc();limit=False
        with ThreadPoolExecutor(max_workers=1) as io:
            futures=[]
            for gid in todo:
                ref=manifest['batches'][gid];group=out/gid
                if (group/'receipt.json').exists():continue
                if time.time()>g['deadline']:
                    limit=True;break
                group.mkdir(exist_ok=True)
                try:
                    lock=(group/'claim').open('xb')
                except FileExistsError:continue
                with lock:lock.write(compact([lease,rank]).encode())
                obj=inp/(gid+'.json');ensure(hashfile(obj)==ref['sha'])
                data=read(obj);ensure(data['stage']==stage and [k for k,v in data['items']]==ref['keys'])
                start=utc();t0=time.monotonic()
                func=sample if stage=='neighbors'else packed.forward
                pairs=list(func(model,data['items'],data['cap']))
                ensure(len(pairs)==ref['n'])
                meta=dict(binding=DPIN,protocol=proto,stage=stage,batch=gid,input=ref['sha'],n=len(pairs),
                   start=start,seconds=time.monotonic()-t0,uuid=u,rank=rank,lease=lease,read_isolation_abi=abi,
                   model='Qwen2.5-14B-Instruct',adapter=False,adapter_digest=None,backend='sdpa-bf16'if stage=='neighbors'else 'flash-packed-bf16',
                   max_allocated=torch.cuda.max_memory_allocated(),max_reserved=torch.cuda.max_memory_reserved())
                futures.append(io.submit(flush,group,pairs,meta));del pairs
                if len(futures)>=2:total+=futures.pop(0).result()
            for fut in futures:total+=fut.result()
        torch.cuda.empty_cache()
        note(stage,started=beg,persisted=total,limit=limit,allocated=torch.cuda.memory_allocated())
    note('return',no_saved_adapter=True,allocated=torch.cuda.memory_allocated())
    os._exit(0)
if __name__=='__main__':main()
"""
(HERE_F/'resident.py').write_text(q)
