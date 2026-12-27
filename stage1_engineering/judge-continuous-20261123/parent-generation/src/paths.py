import hashlib,json,os,sys,time
from pathlib import Path
SRC=Path(__file__).resolve().parent
OUT=SRC.parent
W=OUT.parent
ROOT=W.parents[1]
B=W.parent/'judge-b1-20261123'
OLD=B/'formal'
SOUP=W/'phase3'
DEC=ROOT/'analysis/judge-continuous-20261123/PARENT_GENERATION_DIAGNOSTIC.md'
PY=W.parent/'judge-stage1-20261119/rebuild/env/bin/python'
CPU=Path('/mnt/ultrarag_env/bin/python')
sys.path.extend(map(str,[W/'src',OLD/'src',B/'src']))
def load(p):return json.loads(Path(p).read_bytes())
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(4<<20),b''):h.update(block)
    return h.hexdigest()
def pin(p,h):
    assert sha(p)==h,str(p)
def put(p,r):
    p=Path(p).resolve()
    if OUT not in p.parents:raise PermissionError(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_name(p.name+'.tmp.'+str(os.getpid()))
    with t.open('w') as f:
        json.dump(r,f,ensure_ascii=False,allow_nan=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(t,p)
def audit():
    def check(event,args):
        if event=='socket.connect' and isinstance(args[1],tuple):raise PermissionError('offline')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            name=os.fsdecode(args[0])
            if name.endswith('judge_openai.env'):raise PermissionError(name)
            if args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
                if not name.startswith('/dev/') and OUT not in Path(name).resolve().parents:raise PermissionError(name)
    sys.addaudithook(check)
def receipt(arm,i):return OUT/'retention'/arm/'GSM8K'/f'{i}.json'
def arm_dir(arm):
    assert arm in ('P','L')
    return OUT/'runs'/arm
def inputs():
    p=OUT/'input-lock.json'
    v=load(p)
    for name,h in v['source_hashes'].items():pin(Path(name),h)
    return v
def base_lock():
    from runtime import MODEL
    pin(DEC,'e7d9b4505965ced9ac6918fa722045ab85b03ad34d72e129754f85df57d5fc96')
    pin(SOUP/'summary.json','d0673e2ec6ec20267fe5d7791faee394abb9484c1f1352cf87835d7f496c635e')
    prev=load(SOUP/'summary.json')
    assert prev['new_formal_fits']==0 and len(prev['cumulative_fits'])==4 and not prev['tsr_candidate']
    plan=B/'evaluation-plan.json'
    pin(plan,'11bbb8122310ee0c58ecc5d89a99a4f909a077adf161db425d49e2e6efebeb5b')
    f=load(plan)['generation_retention']
    data=Path(f['source_pins']['GSM8K']['path']);pin(data,f['source_pins']['GSM8K']['sha256'])
    native=OLD/'src/runtime.py';pin(native,'10fddb29e8051dc8cfbfd3b8d0575b1e1d96c4d153a3826161d89af4ee5d5074')
    pin(B/'src/common.py',load(OLD/'validator-lock.json').get('common_sha256',load(W/'formal/runs/L/lineage.json')['code']['common.py']))
    grades=SOUP/'runs/PL/retention.json';pin(grades,'a20af6b546667c06f5a08d60b0ea44ef8b6f56263ace9968e386ba68dd27cfe3')
    ordered=f['indices']['GSM8K'];assert len(ordered)==len(set(ordered))==200
    model_manifest=B/'model-integrity.json'
    meta=load(model_manifest);assert MODEL==Path(meta['path'])
    sources=[DEC,SOUP/'summary.json',plan,data,native,OLD/'validator-lock.json',B/'src/common.py',model_manifest,grades]
    parents={}
    for arm,r in prev['parents'].items():
        pin(model_manifest,r['model_manifest']);folder=Path(r['directory'])
        for key in ('adapter_config.json','adapter_model.safetensors'):pin(folder/key,r['files'][key])
        parents[arm]=dict(directory=str(folder),weights=r['files']['adapter_model.safetensors'],config=r['files']['adapter_config.json'])
    for name,h in meta['verified'].items():pin(MODEL/name,h)
    contrasts=load(grades)['raw']['GSM8K']['grades']
    rows=[]
    for pos,i in enumerate(ordered):
        signatures=[]
        for arm in ('B0','PL'):
            baseline=SOUP/'retention'/arm/'GSM8K'/f'{i}.json'
            score=contrasts[arm][pos];assert score['i']==i
            pin(baseline,score['sha256']);v=load(baseline)
            assert v['decode']==sha(native) and v['validator']==sha(OLD/'validator-lock.json')
            signatures.append([v['question_sha256'],v['input_ids_sha256']])
        assert signatures[0]==signatures[1]
        rows.append(dict(index=i,question_sha256=signatures[0][0],input_ids_sha256=signatures[0][1]))
    spec=dict(source_hashes={str(p):sha(p) for p in sources},parents=parents,base_files=meta['verified'],rows=rows,
              decode=dict(do_sample=False,temperature=None,top_p=None,cap=1024,batch_size=1,eos_token_id=128001,use_cache=True),
              imported_gpu_hours=prev['gpu_hours'],imported_fits=prev['cumulative_fits'])
    target=OUT/'input-lock.json'
    if target.exists():assert load(target)==spec
    else:put(target,spec)
