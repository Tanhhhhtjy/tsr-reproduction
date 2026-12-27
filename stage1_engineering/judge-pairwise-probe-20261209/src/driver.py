from paths import *
from supervisor import pool,ledger
import fcntl,subprocess,traceback
def terminal(action,msg,micro=None):
    summary=dict(route=action,reason=msg,micro=micro,resources=ledger(),utc=utc(),protocol=pin())
    save(RUN/'summary.json',summary);save(RUN/'progress.json',dict(route=action,terminal=True,utc=utc(),gpu_seconds=summary['resources']['gpu_seconds']))
    (RUN/'REPORT.md').write_text(f'# 对比核对诊断\n\n{action}。{msg}\n\n累计 {summary["resources"]["gpu_seconds"]/3600:.3f} A800 卡时。训练 0 步，外部研究 API 0 次。\n')
def main():
    import subprocess
    lock=(RUN/'driver.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    pin()
    manifest=read(OUT.parent/'judge-oracle-reference-20261204/checks/assets.json')
    for name,v in manifest['base_files'].items():
        assert sha(OUT.parents[1]/name)==v['sha256'],name
    save(RUN/'weight-verification.json',dict(manifest=manifest['base_manifest_sha256'],verified=len(manifest['base_files']),utc=utc()))
    pool('micro')
    subprocess.run([str(PY),'-B',str(SRC/'readback.py'),'micro'],check=True)
    mc=read(RUN/'micro.json')
    if mc['valid']<44:
        terminal('STOP_MICRO_FORMAT',f"训练样本微预检有效 {mc['valid']}/48，准入需要 44/48。",mc);return
    pool('formal')
    subprocess.run([str(PY),'-B',str(SRC/'readback.py'),'formal'],check=True)
    subprocess.run([str(PY),'-B',str(SRC/'finalize.py')],check=True)
if __name__=='__main__':
    try:main()
    except Exception as e:
        traceback.print_exc();terminal('INCOMPLETE',str(e));raise
