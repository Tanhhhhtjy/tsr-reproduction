"""Serial campaign. While another job owns the card, only CPU availability checks run."""
import fcntl,json,os,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *
from ledger import record
def probe():
    def query(name,k):
        return [tuple(s.strip() for s in x.split(',')) for x in subprocess.check_output(['nvidia-smi','--query-'+name+'='+k,'--format=csv,noheader,nounits'],text=True).splitlines()]
    cards=query('gpu','index,uuid,name,memory.used,utilization.gpu')
    processes=query('compute-apps','gpu_uuid,pid,used_memory')
    event=dict(time=time.time(),cards=cards,processes=processes)
    with (OUT/'logs/availability.jsonl').open('a') as f:f.write(json.dumps(event)+'\n')
    return [uuid for idx,uuid,name,mem,use in cards if 'A800' in name and '40GB' in name and int(mem)<=4 and int(use)==0 and uuid not in {r[0] for r in processes}]
def attempt(stage):
    seen={}
    while True:
        instant=probe();now=time.time()
        seen={u:seen.get(u,now) for u in instant}
        free=[u for u,since in seen.items() if now-since>=90]
        if not free:
            record('WAITING_FOR_FREE_A800','等待可独占的 A800',f'待执行阶段为 {stage}。为避免在其他任务切换进程时占卡，等待一张连续空闲 90 秒、可加独占锁的 A800。')
            put('progress.json',dict(stage=stage,action='waiting for idle GPU',time=time.time(),ETA_seconds=None,gpu_uuid=None,group_gpu_hours=load(OUT/'resource-ledger.json')['total_group_gpu_hours'],pid=os.getpid(),next_probe_s=45))
            time.sleep(45)
            continue
        cmd=[sys.executable,'-IBu',str(OUT/'src/launch.py'),stage]
        result=subprocess.run(cmd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env={**os.environ,"SINGLECAL_STABLE_UUIDS":",".join(free)})
        with (OUT/'logs/dispatcher.jsonl').open('a') as f:f.write(json.dumps(dict(time=time.time(),stage=stage,argv=cmd,returncode=result.returncode,detail=result.stdout[-1300:]))+'\n')
        if result.returncode==0:return
        if 'no idle lockable GPU' in result.stdout:
            time.sleep(45);continue
        last=sorted((OUT/'leases').glob('*-'+stage+'.json'))
        if last and load(last[-1]).get('error')=='GPU_OCCUPANT_CONFLICT':
            seen={};continue
        raise RuntimeError(f'{stage} exit={result.returncode}, see dispatcher and lease logs')
def main():
    binding()
    with (OUT/'leases/campaign.lock').open('a') as latch:
        fcntl.flock(latch,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for stage,path in [('smoke','preflight/masked-smoke.json'),('formal','formal/fit.json'),('stage1','formal/stage1.json'),('stage2','formal/stage2.json'),('retention','formal/retention.json'),('tsr','formal/tsr.json')]:
            if not (OUT/path).exists():attempt(stage)
            result=load(OUT/path)
            if result.get('passed') is False:
                record('SCIENTIFIC_STOP',f'{stage} 科学门停止',str(result.get('failed',result.get('gates'))))
                put('progress.json',dict(stage=stage,action='scientific stop',finished=time.time(),group_gpu_hours=load(OUT/'resource-ledger.json')['total_group_gpu_hours'],gpu_uuid=None))
                return
            record('RUNNING',f'{stage} 已完成')
        record('GATED_SEQUENCE_COMPLETE','本轮逐级测量结束')
if __name__=='__main__':
    try:main()
    except Exception as exc:
        record('ENGINEERING_STOP','待修复工程故障',str(exc))
        raise

