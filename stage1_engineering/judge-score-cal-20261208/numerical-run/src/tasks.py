from paths import *
def tasks(stage,package,batches,keys=None,model=None,full=False,adapter=None,cap=192,context=8192,worker=None):
    d=RUN/'inputs'/package;seal=read(d/'seal.json');idx=read(d/'index.json')
    order=sorted(idx if keys is None else keys,key=lambda k:(idx[k]['n'],k))
    jobs=[]
    for b in batches:
        for j in range(0,len(order),b):
            group=order[j:j+b]
            jobs.append(dict(id=f'B{b}-{j//b:05d}',keys=group,b=b))
    rt=objhash([filehash(SRC/(worker or 'generate.py')),read(RUN/'checks/asset-admission.json')['env'],'native-sdpa-bf16-deterministic'])
    cfg=dict(protocol=PIN,stage=stage,package=package,cap=cap,context=context,model=model or seal['model'],adapter=adapter,full=full,seal=filehash(d/'seal.json'),runtime=rt,groups=jobs)
    if worker:cfg['worker']=worker
    f=RUN/'checks'/f'{stage}-tasks.json'
    if f.exists():assert read(f)==cfg
    else:save(f,cfg)
    return cfg
