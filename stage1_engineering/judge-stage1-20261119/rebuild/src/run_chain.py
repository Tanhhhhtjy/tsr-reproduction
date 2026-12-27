"""Execute one versioned, stop-at-Mf1 protocol with preserved inputs and stage receipts."""
import argparse
import re
import concurrent.futures
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import yaml

B=Path(__file__).resolve().parents[1];ROOT=B.parents[2];SRC=B/'src';ARCH=next((ROOT/'tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/runs').glob('tsr-llama31-8b-cap2500-judge0-1113a'))
sys.path.insert(0,str(SRC))
from check_gpus import probe
PY=B/'env/bin/python'
ID=(B/'run-id.txt').read_text().strip()
now=lambda:dt.datetime.now().astimezone().isoformat()
def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n');tmp.replace(path)
def hashfile(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for c in iter(lambda:f.read(8<<20),b''):h.update(c)
    return h.hexdigest()
def eta(work):
    def compute_step(name):
        p=work/'logs'/(name+'.log')
        if not p.is_file():return None
        times=re.findall(rb'1/1 \[[^\]]*?,\s*([0-9.]+)s/it\]',p.read_bytes())
        return float(times[0]) if times else None
    imports=[]
    gs=sorted((work/'data/iter0').glob('0_chosen_judgement.json.part*.metrics.json'))
    early=work/'logs/first-generation.json'
    if gs or early.exists():
        m=json.loads((gs[0] if gs else early).read_bytes())
        for c in m['calls']:
            if c['elapsed_s']>0:
                imports.append((c['kind'], c['requests']/c['elapsed_s'],c['output_tokens']/c['elapsed_s']))
    step_s=compute_step('Mf0')
    if step_s is None and (work/'logs/first-dpo-step.json').exists():
        step_s=json.loads((work/'logs/first-dpo-step.json').read_bytes())['seconds']
    report=[f'# 重建 ETA（{now()}）',f'Run {ID}，测量来自 {work.name}。']
    estimates={}
    if imports:
        report += [f'{k} 实测单卡 {req:.2f} 回答/秒，{tok:.1f} 输出 token/秒。' for k,req,tok in imports]
        rates={k:v for k,v,_ in imports}
        if 'response_generation' in rates and 'self_judge' not in rates:
            report.append(f'仅按首片回答生成吞吐，175,000 条回答的八卡生成投影约 {175000/rates["response_generation"]/8/3600:.2f} 小时。自评耗时待首片返回。')
        if len(rates)==2:
            estimates['inference']=(175000/rates["response_generation"]+175000/rates["self_judge"])/8/3600
            report.append(f'正式两轮共 175,000 次回答生成、175,000 次自评。按 8 卡与此短分片吞吐，纯生成/自评基准投影约 {estimates["inference"]:.2f} 小时（另计模型加载与 I/O）。')
    if step_s:
        histref=[]
        for n in ('Mf0','M1','Mf1'):
            trainer=next((ARCH/'training'/n).glob('**/trainer_state.json'),None)
            if trainer:histref.append(json.loads(trainer.read_bytes())['global_step'])
        report.append(f'DPO smoke 单步实测 {step_s:.2f} 秒（含短 run 的启动开销）。')
        if histref:
            estimates['dpo']=sum(histref)*step_s/3600
            report.append(f'以原 run 三段 {histref} 步作工作量代理，当前 DPO 计算投影 {estimates["dpo"]:.2f} 小时。')
    sft=work/'models/M0/trainer_state.json'
    if sft.exists():
        sft_s=compute_step('M0')
        old_steps=json.loads((ARCH/'training/M0/trainer_state.json').read_bytes())['global_step']
        if sft_s:
            estimates['sft']=old_steps*sft_s/3600
            report.append(f'SFT smoke 进度条首步实测 {sft_s:.2f} 秒，以原 run 的 {old_steps} 步粗估，纯训练约 {estimates["sft"]:.2f} 小时。')
            sft_receipt=work/'logs/M0.json'
            if sft_receipt.is_file():
                overhead=json.loads(sft_receipt.read_bytes())['seconds']-sft_s
                report.append(f'SFT smoke 除首步计算外，加载、预处理、导出与 optimizer 落盘合计约 {overhead/60:.1f} 分钟。正式链有四个训练阶段、四个阶段末 optimizer 断点及完整哈希；I/O 额外计时。')
    if len(estimates)==3:report.append(f'以 smoke 完毕为起点，完整重建的训练与生成合计投影约 {sum(estimates.values()):.2f} 小时；另计模型装载、NFS I/O、哈希。正式外评另按 0.5–1.5 小时规划。')
    if not step_s:report.append('DPO 首步实测待取得。')
    (B/'ETA_UPDATE.md').write_text('\n\n'.join(report)+'\n')
def gpus(stage):
    state=probe()
    if not state['ok']:
        save(B/'logs'/f'GPU-CONFLICT-{stage}.json',dict(time=now(),**state));raise RuntimeError('eight GPUs unavailable: '+stage)
    return state
def command(stage,cmd,env,logdir,fleet=None,notify=None):
    logdir.mkdir(parents=True,exist_ok=True); start=time.monotonic();a=now()
    with (logdir/(stage+'.log')).open('a',buffering=1) as f:
        print('\n',a,json.dumps(list(map(str,cmd))),file=f)
        proc=subprocess.Popen(list(map(str,cmd)),cwd=SRC,env=env,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            while proc.poll() is None:
                if notify:notify()
                time.sleep(1)
        except BaseException:
            if proc.poll() is None:os.killpg(proc.pid,signal.SIGTERM)
            proc.wait();raise
        code=proc.returncode
    rec=dict(stage=stage,run_id=ID,start=a,end=now(),seconds=time.monotonic()-start,argv=list(map(str,cmd)),exit=code,
             visible=env.get('CUDA_VISIBLE_DEVICES',''),gpu_before=fleet,
             hardware_env={k:env[k] for k in ('TSR_STAGE1_CPU_OFFLOAD','TSR_VLLM_CPU_OFFLOAD_GIB') if k in env})
    save(logdir/(stage+'.json'),rec)
    save(logdir/'attempts'/f'{stage}-{a.replace(":","_")}.json',rec)
    if code:raise RuntimeError(f'{stage} failed ({code}), see {logdir}/{stage}.log')
    return rec
def io_environment(work):
    return dict(os.environ,TSR_DIR=str(SRC/'frozen/third_party/TSR'),TSR_RANK_CACHE_ROOT=str(work/'cache/ranks'),
        TSR_TENSORBOARD_LOCAL_ROOT=str(work/'logs/tensorboard'),TSR_SELF_JUDGE_TEMPERATURE='0',
        TSR_DROP_INVALID_SCORES='1',TSR_PERFORMANCE_PROFILE='h200-fast',TSR_VLLM_MAX_BATCHED_TOKENS='16384',
        TSR_VLLM_MAX_SEQS='512',HF_HUB_OFFLINE='1',HF_DATASETS_OFFLINE='1',
        HF_DATASETS_CACHE=str(work/'cache/datasets'),CUDA_VISIBLE_DEVICES='',PATH=str(PY.parent)+':'+os.environ['PATH'])
def train(work,stage,init,data,smoke):
    out=work/'models'/stage; stamp=out/'.done.json'
    if stamp.is_file():return
    c=yaml.safe_load((ARCH/'configs'/(stage+'.yaml')).read_text())
    c.update(model_name_or_path=str(init),dataset_mixer={str(data):1.0},output_dir=str(out),per_device_train_batch_size=1,
        gradient_accumulation_steps=4,save_strategy='steps',save_steps=1_000_000,save_only_model=False,save_total_limit=None,push_to_hub=False)
    if smoke:c.update(max_steps=1,do_eval=False,eval_strategy='no')
    cfg=work/'configs';cfg.mkdir(exist_ok=True,parents=True);spec=cfg/(stage+'.yaml');spec.write_text(yaml.safe_dump(c,sort_keys=False))
    ds=json.loads((ARCH/'source_snapshot/configs/deepspeed-fast.json').read_bytes())
    ds['zero_optimization'].update(stage=3,stage3_gather_16bit_weights_on_model_save=True)
    cpu_offload=os.getenv('TSR_STAGE1_CPU_OFFLOAD')=='1' and stage!='M0'
    if cpu_offload:
        ds['zero_optimization']['offload_optimizer']={'device':'cpu','pin_memory':True}
        ds['zero_force_ds_cpu_optimizer']=False  # retain the original torch.optim.AdamW
    layout=stage+('-cpu-optimizer' if cpu_offload else '-gpu-optimizer')
    dfile=cfg/(layout+'.deepspeed.json');save(dfile,ds)
    ac=yaml.safe_load((ARCH/'source_snapshot/configs/accelerate-fast.yaml').read_text())
    ac['deepspeed_config'].update(deepspeed_config_file=str(dfile),zero3_init_flag=True)
    afile=cfg/(layout+'.accelerate.yaml');afile.write_text(yaml.safe_dump(ac))
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    fleet=gpus(stage);env=io_environment(work);env['CUDA_VISIBLE_DEVICES']=','.join(r[1] for r in fleet['rows'])
    mode='run_sft' if stage=='M0' else 'run_dpo'
    log_path=work/'logs'/(stage+'.log')
    offset=log_path.stat().st_size if log_path.exists() else 0
    train_started=None
    def monitor():
        nonlocal offset,train_started
        if not (smoke and stage=='Mf0') or (work/'logs/first-dpo-step.json').exists():return
        with log_path.open('rb') as stream:
            stream.seek(offset);chunk=stream.read();offset=stream.tell()
        if b'Running training' in chunk or b'***** Running training' in chunk:train_started=time.monotonic()
        if train_started is not None and (b'1/1 [' in chunk or re.search(rb"'rewards/(chosen|accuracies)'",chunk)):
            save(work/'logs/first-dpo-step.json',dict(at=now(),seconds=time.monotonic()-train_started))
            eta(work)
    rec=command(stage,[PY,'-I','-B','-m','accelerate.commands.launch','--config_file',afile,'--num_processes','8',
        '--main_process_port',port,'--no_python',SRC/'rank_entry.sh',mode,spec],env,work/'logs',fleet,monitor if smoke and stage=='Mf0' else None)
    state=json.loads((out/'trainer_state.json').read_bytes())
    if not (out/'config.json').is_file() or not list(out.glob('*.safetensors')) or state['global_step']<1:raise RuntimeError('model export incomplete')
    if smoke and stage=='Mf0':eta(work)
    import math
    if any(not math.isfinite(v) for row in state['log_history'] for v in row.values() if isinstance(v,float)):raise ValueError('nonfinite metrics')
    files=[p for p in sorted(out.rglob('*')) if p.is_file()]
    with concurrent.futures.ThreadPoolExecutor(8) as hashers:
        digests=dict(zip((str(p.relative_to(out)) for p in files),hashers.map(hashfile,files)))
    save(stamp,dict(run_id=ID,global_step=state['global_step'],steps_per_second=state['global_step']/rec['seconds'],files=digests))
def infer(work,tag,mode,model,inp,dest,limit,extra=None):
    stamp=work/'logs'/(tag+'.merged.json')
    if stamp.exists():return
    dest.parent.mkdir(parents=True,exist_ok=True);fleet=gpus(tag);base=io_environment(work)
    def one(i):
        part=Path(str(dest)+f'.part{i}')
        argv=[PY,'-I','-B',SRC/'isolated_entry.py','tsr_shard',mode,'--model',model,'--input',inp,
              '--out',part,'--shard',str(i),'--nshards','8','--seed','42','--vllm_seed',str(42+i),'--limit',str(limit)]
        if extra:argv+=['--extra-judge-input',extra[0],'--extra-judge-out',str(extra[1])+f'.part{i}']
        command(tag+f'.shard{i}',argv,dict(base,CUDA_VISIBLE_DEVICES=fleet['rows'][i][1]),work/'logs',fleet)
        return i
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        jobs=[pool.submit(one,i) for i in range(8)]
        first=True
        for ready in concurrent.futures.as_completed(jobs):
            i=ready.result()
            if first and work.name=='smoke' and mode=='genjudge':
                eta(work);first=False
    metrics=[]
    for path in ([dest,extra[1]] if extra else [dest]):
        rows=[]
        for i in range(8):
            part=Path(str(path)+f'.part{i}');rows+=json.loads(part.read_bytes())
        if len(rows)!=(limit or 5000) or any(len(r['responses'])!=7 for r in rows):raise ValueError('incomplete generated pool')
        save(path,rows)
    for i in range(8):metrics.append(json.loads(Path(str(dest)+f'.part{i}.metrics.json').read_bytes()))
    calls=[c for m in metrics for c in m['calls']]
    if any(c['temperature']!=(0 if c['kind']=='self_judge' else 1) or c['max_tokens']!=1024 for c in calls):raise ValueError('sampling protocol differs')
    save(stamp,dict(files={str(p):hashfile(p) for p in ([dest,extra[1]] if extra else [dest])},calls=calls,shard_seconds=[m['total_s'] for m in metrics]))
def pairs(work,out,cur,past,fut=None,allow_empty_smoke=False):
    if (out/'complete.json').exists():return
    cmd=[PY,'-I','-B',SRC/'isolated_entry.py','build_pairs','future' if fut else 'past','--chosen',cur,'--rejected',past,'--out',out,
         '--filter','--rej_tie','mi','--different-text','--max-chosen-characters','2500','--drop-invalid-scores']
    if fut:cmd+=['--future',fut]
    command('pair-'+out.parent.name+'-'+out.name,cmd,io_environment(work),work/'logs')
    stats=json.loads((out/'stats.json').read_bytes())
    if not stats['n_pairs']:
        if not (allow_empty_smoke and work==B/'smoke'):raise ValueError('pair gate failed: zero pairs')
    elif stats['gap_min']<=0 or stats['chosen_length_max']>2500:raise ValueError('pair gate failed')
    save(out/'complete.json',dict(rows=stats['n_pairs'],sha256=hashfile(out/'train.json')))

def smoke_dpo_data(work):
    if work!=B/'smoke':raise ValueError('development data only permitted for a disposable smoke')
    sys.path.insert(0,str(B.parent))
    from assets import DEV_DATA, dev_ids, qa_rows
    qa=qa_rows(); ids=sorted(dev_ids()[0])[:128]
    d=work/'engineering-only-old-S300';d.mkdir(parents=True,exist_ok=True)
    inputs=[]
    for label in ('chosen','rejected'):
        path=DEV_DATA/f'1_{label}_judgement.json'
        raw=json.loads(path.read_bytes());subset=[raw[i] for i in ids]
        if any(x['prompt']!=qa[i] or len(x['responses'])!=7 for i,x in zip(ids,subset)):raise ValueError('old dev row mismatch')
        dest=d/(label+'.json');save(dest,subset)
        inputs.append(dict(path=str(path),sha256=hashfile(path),subset=str(dest),subset_sha256=hashfile(dest)))
    save(d/'binding.json',dict(purpose='only validate DPO execution on old S300; never used as a reconstruction input',
                               run=ID,rows=ids,inputs=inputs))
    pairs(work,d/'D1',d/'chosen.json',d/'rejected.json')
    return d/'D1'
def check_base():
    cert=json.loads((B/'base-verification.json').read_bytes())
    expected=json.loads((ARCH/'provenance/base-model-manifest.json').read_bytes())['files']
    if {x['file']:x['sha256'] for x in cert['files']}!={x['file']:x['sha256'] for x in expected}:raise ValueError('missing verified Base files')
    cached=B/'input-check.json'
    expected_data={x['path']:x['sha256'] for x in json.loads((ARCH/'provenance/dataset-manifest.json').read_bytes())}
    staged=json.loads((B/'data-verification.json').read_bytes())['files']
    if {x['file']:x['sha256'] for x in staged}!=expected_data:raise ValueError('input training manifest differs from PR1')
    if cached.exists():
        checked=json.loads(cached.read_bytes())['files']
        checks={str(Path('base')/x['file']):x['sha256'] for x in expected}
        checks.update({str(Path('data')/k):v for k,v in expected_data.items()})
        if {x['file']:x['sha256'] for x in checked}!=checks:raise ValueError('input check belongs to different assets')
        for x in checked:
            s=(B/x['file']).stat()
            if (s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_ino)!=(x['size'],x['mtime_ns'],x['ctime_ns'],x['inode']):
                raise ValueError('input changed after SHA-256 verification: '+x['file'])
        return
    for entry in expected:
        if hashfile(B/'base'/entry['file'])!=entry['sha256']:raise ValueError('Base changed: '+entry['file'])
    for entry in staged:
        if hashfile(B/'data'/entry['file'])!=entry['sha256']:raise ValueError('data changed')
def run(smoke):
    check_base();work=B/('smoke' if smoke else 'run');work.mkdir(exist_ok=True)
    if not smoke and not (B/'smoke/PASSED.json').is_file():raise ValueError('missing actual isolated smoke')
    md=work/'models';data=work/'data';train_data=B/'data/sft_data';q=[B/'data/SelfPlayBeginData'/x for x in ('qa1.jsonl','qa2.jsonl')]
    if smoke:
        small=work/'inputs/sft_data';small.mkdir(parents=True,exist_ok=True)
        for f in train_data.iterdir():
            lines=f.read_bytes().splitlines(keepends=True)
            (small/f.name).write_bytes(b''.join(lines[:16 if f.name.startswith('ultra') else 192]))
        train_data=small
    train(work,'M0',B/'base',train_data,smoke)
    d=data/'iter0';current=d/'0_chosen_judgement.json';future=d/'0_future_judgement.json';n=80 if smoke else 0
    infer(work,'iter0-current','genjudge',md/'M0',q[0],current,n)
    pairs(work,d/'D1',current,current,allow_empty_smoke=smoke)
    source=d/'D1'
    native_rows=json.loads((source/'complete.json').read_bytes())['rows']
    if smoke and native_rows<32:source=smoke_dpo_data(work)
    train(work,'Mf0',md/'M0',source,smoke)
    if smoke:
        save(work/'PASSED.json',dict(run_id=ID,time=now(),sft_steps=1,dpo_steps=1,gen_rows=n,per_prompt=7,
            native_smoke_d1=native_rows,disposable_dpo_input=str(source),dpo_sha256=hashfile(source/'train.json')));return
    answer=d/'0_future_response.json'
    infer(work,'iter0-future-response','gen',md/'Mf0',q[0],answer,0)
    infer(work,'iter0-future-judge','judge',md/'M0',answer,future,0)
    pairs(work,d/'D2',current,current,future)
    train(work,'M1',md/'M0',d/'D2',False)
    d=data/'iter1';pastresp=d/'1_rejected_response.json';past=d/'1_rejected_judgement.json';cur=d/'1_chosen_judgement.json'
    infer(work,'iter1-past','gen',md/'M0',q[1],pastresp,0)
    infer(work,'iter1-current','genjudge',md/'M1',q[1],cur,0,extra=(pastresp,past))
    pairs(work,d/'D1',cur,past)
    train(work,'Mf1',md/'M1',d/'D1',False)
    futresp=d/'1_future_response.json';fut=d/'1_future_judgement.json'
    infer(work,'iter1-future-response','gen',md/'Mf1',q[1],futresp,0)
    infer(work,'iter1-future-judge','judge',md/'M1',futresp,fut,0)
    pairs(work,data/'iter1_future_tie_charcap_distinct/D2',cur,past,fut)
    save(work/'complete.json',dict(run_id=ID,time=now(),models=['M0','Mf0','M1','Mf1']))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['smoke','full','witness']);args=parser.parse_args()
    with (B/'gpu-job.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.action=='witness':
            fleet=gpus('witness');env=io_environment(B/'smoke');env['CUDA_VISIBLE_DEVICES']=','.join(r[1] for r in fleet['rows'])
            command('eight-gpu-witness',[PY,'-I','-B','-m','torch.distributed.run','--standalone','--nproc-per-node','8',
                '--no_python',PY,'-I','-B',SRC/'gpu_witness.py'],env,B/'logs',fleet)
        else:run(args.action=='smoke')
