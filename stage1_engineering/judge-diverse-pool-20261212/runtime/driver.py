"""Detached, single-owner orchestration. No scientific retries or judge access before release."""
from paths import *
from supervisor import ledger,pool
from pipeline import generate_jobs,join_generation,scalar_jobs,join_scalar,publish,collect,immutable
import fcntl,subprocess,traceback
start=time.monotonic()
def state(stage):
    record=dict(stage=stage,gpu_seconds=ledger()['gpu_seconds'],utc=utc(),protocol=pin(),terminal=False)
    save(RUN/'progress.json',record)
    with (RUN/'logs/stages.jsonl').open('a') as f:f.write(json.dumps(record)+'\n')
def script(name,*args):
    argv=[str(PY),'-B',str(SRC/name),*args]
    with (RUN/'logs/commands.jsonl').open('a') as f:f.write(json.dumps(dict(argv=argv,sha256=sha(SRC/name),at=utc()))+'\n')
    subprocess.run(argv,check=True)
def stop():
    info=traceback.format_exc()
    (RUN/'logs/stop.txt').write_text(info)
    book=ledger();save(RUN/'resource-ledger.json',book)
    prev=read(RUN/'progress.json') if (RUN/'progress.json').exists() else {}
    finished={f:read(RUN/(f+'.json')) for f in ['generation','scalar','safety-summary','comparison-sealed','independent'] if (RUN/(f+'.json')).exists()}
    stages={s:len(list((RUN/'raw'/s).glob('*/receipt.json'))) for s in ['generation','scalar','comparison']}
    summary=dict(route='INCOMPLETE',stage=prev.get('stage'),protocol=pin(),completed=finished,raw_receipts=stages,error=info.splitlines()[-1][:300],at=utc(),gpu_seconds=book['gpu_seconds'],external_api=0,training_steps=0)
    save(RUN/'summary.json',summary);save(RUN/'progress.json',dict(**summary,terminal=True))
    (RUN/'REPORT.md').write_text(f"""# 多样候选诊断 · INCOMPLETE

流程停于 {summary['stage']}。错误记录见 [日志](logs/stop.txt)。已完成阶段及其实际计数见 [汇总](summary.json)。已封存的批次或方向回执为 {stages}。

累计 {book['gpu_seconds']/3600:.4f} A800 卡时。训练 0 步，外部研究 API 0 次。当前无法形成完整判定。
""")
def run():
    state('preflight')
    assert pin()=='d8ab706b4ead4c72a4907f365700451f740cf9c3644d2525257a18da1353a30c'
    assert len(read(RUN/'weights.json')['files'])==17
    for p,h in read(OUT/'protocol-draft.json')['pins'].items():assert sha(OUT.parents[1]/p)==h,p
    save(RUN/'runtime-start.json',dict(pid=os.getpid(),session=os.getsid(0),start=utc(),protocol=pin(),scripts={p.name:sha(p) for p in SRC.glob('*.py')}))
    generate_jobs()
    pool('generation')
    state('seal_generation');join_generation()
    scalar_jobs();pool('scalar')
    state('screen_join');join_scalar()
    state('safety_review');script('review.py','safety')
    state('authorize');publish()
    state('comparison');pool('comparison')
    state('seal_comparison');receipts=collect('comparison')
    for k,r in receipts.items():assert sha(RUN/'raw/comparison'/k/'logits.safetensors')==r['raw_sha256']
    immutable(RUN/'comparison-sealed.json',dict(total=len(receipts),index_sha=sha(RUN/'comparison-index.json'),protocol=pin()))
    state('blind_comparison');script('review.py','preference')
    state('cpu_recompute');script('finish.py','reduce')
    state('independent_verification');script('independent.py')
    state('report');script('finish.py','report')
if __name__=='__main__':
    os.umask(0o077)
    with (RUN/'driver.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:run()
        except Exception:stop();raise

