"""CPU input staging. Targets and truth stay in the coordinator until the right gate."""
from shared import *
import shutil
from array import array

def cp(source,dest):
    if dest.exists():
        assert sha(source)==sha(dest),dest
    else:
        dest.parent.mkdir(parents=True,exist_ok=True)
        tmp=dest.with_suffix('.copy');shutil.copyfile(source,tmp);tmp.replace(dest)
def verify_archive():
    old_intact();p=protocol()
    for k,h in p['inputs'].items():assert sha(ROOT/k)==h,k
    model=read(ENG/'judge-oracle-reference-20261204/checks/assets.json')['base_files']
    assert digest(model)==p['model']['base_manifest_sha256']
    for k,v in model.items():assert sha(ROOT/k)==v['sha256'] and (ROOT/k).stat().st_size==v['bytes']
    assert read(OLD/'resource-ledger.json')['gpu_seconds']==0
    from importlib.metadata import version
    archived_env=read(OLD/'checks/assets.json')['env']
    versions={k:version(k) for k in archived_env['packages']}
    assert versions==archived_env['packages'] and sys.version==archived_env['python']
    assert runtime_hashes()==read(BUNDLE/'checks/source-hashes.json')
    return {'protocol':PIN,'versions':versions,'base_files':len(model),'acceptance':sha(ACCEPT),'files':len(p['inputs']),'base':digest(model),'runtime':sha(BUNDLE/'checks/source-hashes.json'),'old':sha(OLD/'evidence-index.json')}
def put_package(dest,rows,repeats):
    from itertools import chain
    dest.mkdir(parents=True,exist_ok=True);index=[];offset=0
    assert sys.byteorder=='little' and array('i').itemsize==4
    with (dest/'ids.tmp').open('wb') as fi,(dest/'mask.tmp').open('wb') as fm:
        for key,ids,mask in rows:
            assert len(ids)==len(mask)>0 and min(mask)>=0 and max(mask)==1 and mask[-1]
            array('i',ids).tofile(fi);fm.write(bytes(mask))
            index.append(dict(key=key,offset=offset,length=len(ids),layout=layout_hash(ids,mask)));offset+=len(ids)
    assert len({r['key'] for r in index})==len(index)
    for temp,final in [('ids.tmp','ids.bin'),('mask.tmp','mask.bin')]:
        p=dest/temp;q=dest/final
        if q.exists():assert sha(p)==sha(q);p.unlink()
        else:p.replace(q)
    seal(dest/'index.json',index);seal(dest/'repeats.json',repeats)
def prepare_grade(stage):
    d=stage_input(stage);kind=GENERATIONS[stage][0]
    d.mkdir(parents=True,exist_ok=True)
    if kind in ('held','train'):
        expected=read(OLD/'checks/blind-layouts.json')['packages'][kind]['files']
        for k,h in expected.items():
            assert sha(OLD/'blind'/kind/k)==h;cp(OLD/'blind'/kind/k,d/k)
    elif kind=='dialogue':
        prompts=read(R/'private/dialogue-prompts.json')
        put_package(d,((k,v['ids'],[1]*len(v['ids'])) for k,v in sorted(prompts.items())),[])
    elif kind=='public':
        import numpy as np
        src=CAL/'formal/inputs/public';rows=read(src/'schedule.json')
        ids=np.memmap(src/'ids.bin',mode='r',dtype='<i4');m=np.memmap(src/'mask.bin',mode='r',dtype='u1')
        def layouts():
            for r in rows:
                i=r['offset'];n=r['n'];x=ids[i:i+n].tolist();mm=m[i:i+n].tolist()
                assert [hashlib.sha256(np.array(v,dtype='<i4').tobytes()).hexdigest() for v in (x,mm,range(n))]==r['layout_sha256']
                yield r['key'],x,mm
        first=min(x['key'].rsplit('_',1)[0] for x in rows if x['key'].startswith('hs2-'))
        put_package(d,layouts(),[k+'_'+str(j) for k in ['anchor-1',first] for j in (0,1)])
    elif kind=='pool':
        import numpy as np
        from transformers import AutoTokenizer
        sys.path.insert(0,str(R/'src'));from contract import d_layout
        tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
        refs=read(CAL/'evidence/replay-index.json');idx={r['key']:r for r in refs};out=[];texts={}
        for q in read(SELF/'evidence/self-prompts.json'):
            group=q['id'];texts[group]=[]
            for j in range(7):
                r=idx[group+'/'+str(j)];f=SELF/'amended'/r['receipt'];assert sha(f)==r['raw_receipt_sha256']
                txt=read(f)['slots'][j]['text'];assert hashlib.sha256(txt.encode()).hexdigest()==r['target_text_sha256'] and hashlib.sha256(q['question'].encode()).hexdigest()==r['question_sha256']
                x,m,pos=d_layout(tok,q['question'],txt)
                legacy=read(SELF/'amended/raw/Qwen/unique'/group/('D'+str(j))/'receipt.json')
                assert [hashlib.sha256(np.asarray(vec,dtype='<i4').tobytes()).hexdigest() for vec in (x,m,pos)]==[legacy[name] for name in ('input_sha256','mask_sha256','position_sha256')]
                out.append((group+'_'+str(j),x,m));texts[group].append(txt)
        order=list(texts);assert len(order)==16
        seal(F/'checks/pool-texts.json',{'order':order,'groups':texts})
        put_package(d,out,[order[0]+'_'+str(j) for j in range(7)])
    jobs=request_list(stage)
    seal(F/'checks'/('package-'+kind+'.json'),dict(files=files(d),requests=len(jobs),protocol=PIN))
def prepare_fit_inputs():
    d=F/'inputs';d.mkdir(parents=True,exist_ok=True)
    for name in ('ids.bin','mask.bin','bt.json','score.json','anchor-index.json'):cp(J/name,d/name)
    for k in ['ids.bin','mask.bin']:cp(stage_input('prefix')/k,d/('program-'+k))
    cp(R/'private/blocks.json',d/'blocks.json')
    pairs=read(R/'private/train-pairs.json');seal(d/'program-pairs.json',{r['id']:r for r in pairs})
    pre=read(F/'checks/prefix-values.json');index=read(stage_input('prefix')/'index.json')
    prog={r['key']:dict(offset=r['offset'],n=r['length'],prefix=pre[r['key']]['prefix']) for r in index}
    assert len(prog)==1536 and all(isinstance(v['prefix'],list) for v in prog.values())
    seal(d/'program.json',prog)
    dialogue={}
    for key,v in read(R/'private/dialogue-prompts.json').items():
        rr=read(output_dir('dialogue')/('u-'+key)/'receipt.json')
        dialogue[key]=dict(prefix=v['ids'],target=rr['output_ids'],eos=rr['stop']=='EOS',source=sha(output_dir('dialogue')/('u-'+key)/'receipt.json'))
    assert len(dialogue)==24
    seal(d/'dialogue.json',dialogue)
    blocks=read(d/'blocks.json');bt=read(d/'bt.json');program={r['id']:r for r in pairs}
    def length(v):return v['n']+len(v['prefix'])
    def plen(keys,bank):return sum(length(bank[k]) for k in keys)
    def hlen(s):return plen([f"{s['position']:04}-{j}" for j in (0,1)],bt)
    human=[s for b in blocks for s in b['human'] if s['mask']]
    sizes=[sum(hlen(s) for s in b['human'] if s['mask']) for b in blocks]
    order=sorted(range(1277),key=lambda i:(sizes[i],i));quart=[order[len(order)*j//8]+1 for j in (1,3,5,7)]
    bins={str(i+1):group for group in range(4) for i in order[group*1277//4:(group+1)*1277//4]}
    plan=dict(quartiles=quart,bins=bins,longest_key=max(bt,key=lambda k:length(bt[k])),longest_human=max(human,key=hlen),shortest_human=min(human,key=hlen),
              longest_program=max(program,key=lambda k:plen(program[k]['keys'],prog)),shortest_program=min(program,key=lambda k:plen(program[k]['keys'],prog)),
              masked_blocks=[b['step'] for b in blocks if any(not h['mask'] for h in b['human'])])
    seal(d/'smoke-plan.json',plan);seal(F/'checks/fit-inputs.json',dict(protocol=PIN,files=files(d),schedule=sha(d/'blocks.json')))
