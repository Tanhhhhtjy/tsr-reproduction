"""Read-only project/transport evidence. Does not authenticate or submit jobs."""
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import socket
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUN_NAME = 'tsr-llama31-8b-cap2500-judge0-1113a'
ARCH = ROOT/'tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113'
RUN = ARCH/'runs'/RUN_NAME
SNAP = RUN/'source_snapshot/src'
OLD = next((ROOT/'tsr-collab-qst137-20261108/dl/x').glob('*/experiments/tsr-singlecopy-20261104-best'))
UP = OLD/'source_snapshot/upstream/tsr/self_generate_vllm_all_iterJudge.py'
QA = OLD/'inputs/SelfPlayBeginData/qa2.jsonl.gz'
DEV_DATA = ROOT/'tsr-collab-qst137-20261108/ours/x/pipeline_data/iter1'
DIAG = ROOT/'tsr-diag-20261109'
SOURCE = json.loads((RUN/'provenance/source-sha256.json').read_text())
NAMES = ('chosen','rejected','future')
QA_HASH = 'e5403e71f32cb054ad97d4e5e258fb3ec15b949e8639492964635b4e5b26abf3'
def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4 << 20), b''):
            h.update(block)
    return h.hexdigest()
def qa_rows():
    data = gzip.decompress(QA.read_bytes())
    if hashlib.sha256(data).hexdigest() != QA_HASH:
        raise ValueError('qa2 digest mismatch')
    return [json.loads(x)['prompt'] for x in data.splitlines()]
def dev_ids():
    sets = []
    for name in ('ours_sample','sample'):
        path = DIAG/'out'/(name+'.json')
        rows = json.loads(path.read_text())['S300']
        if len(set(rows)) != 300 or any(type(i) != int or not 0 <= i < 5000 for i in rows):
            raise ValueError(name)
        sets.append(set(rows))
    if len(set.union(*sets)) != 568:
        raise ValueError('unexpected development sample union')
    return sets
def show(cmd):
    r=subprocess.run(cmd, text=True, capture_output=True)
    print(cmd, 'exit',r.returncode, (r.stdout+r.stderr).strip())
def main():
    print('node',socket.gethostname())
    show(['nvidia-smi','--query-gpu=index,name,memory.used,memory.total,utilization.gpu','--format=csv'])
    show(['sinfo','-h','-o','%P %N'])
    print('kubectl',shutil.which('kubectl'),'KUBECONFIG set',bool(os.getenv('KUBECONFIG')))
    for p in [Path('/mnt/sn-007'),Path.home()/'.kube/config',Path('/var/run/secrets/kubernetes.io/serviceaccount'),
              Path.home()/'.ssh/config',Path.home()/'.cache/tsr-seeta/judge_openai.env']:
        print('exists',p,p.exists())
    show(['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=4','seeta','true'])
    file=Path.home()/'.seetacloud-env'
    if file.is_file():
        # Read only the known endpoint fields. Do not use credentials.
        cfg={k:shlex.split(v)[0] for k,v in (line.removeprefix('export ').split('=',1) for line in file.read_text().splitlines() if '=' in line) if k in ('SC_HOST','SC_PORT')}
        if cfg['SC_HOST'].endswith('.seetacloud.com') and int(cfg['SC_PORT'])==33294:
            try:
                with socket.create_connection((cfg['SC_HOST'],33294),timeout=5): print('dev TCP reachable')
            except OSError as e: print('dev TCP',type(e).__name__,e.errno,e.strerror)
    show(['curl','--proxy','socks5h://127.0.0.1:18080','--noproxy','','--max-time','8','-sS','-o','/dev/null','-w','HTTP %{http_code}','https://api.openai.com/v1/models'])
    print('JUDGE_API_KEY supplied as env',bool(os.getenv('JUDGE_API_KEY')))
    manifest=json.loads((ARCH/'manifest.json').read_text())
    for path in [ARCH/'README.md',RUN/'provenance/run-plan.json',RUN/'provenance/job.json',RUN/'provenance/dataset-manifest.json',
        RUN/'training_metrics/iter1-consumed-caches.json',RUN/'pair_statistics/iter1_future_tie_charcap_distinct/D2/stats.json',
        SNAP/'length_pairing.py',SNAP/'score_validation.py',SNAP/'build_pairs.py',UP,QA,DIAG/'out/sample.json',DIAG/'out/ours_sample.json']:
        print('file',path.relative_to(ROOT),sha(path))
    print('archive manifest type',type(manifest).__name__)
    print('cache record', (RUN/'training_metrics/iter1-consumed-caches.json').read_text())
    plan=json.loads((RUN/'provenance/run-plan.json').read_text())
    trial=Path(plan['run_dir'])/'trial'
    for path in [trial/'models'/n for n in ('M0','M1','Mf1')]+[trial/'data/iter1'/f'1_{n}_judgement.json' for n in NAMES]+[trial/'data/iter1_future_tie_charcap_distinct/D2/train.json']:
        print('readable from this node',path, os.access(path,os.R_OK))
    q=qa_rows(); ids=set.union(*dev_ids()); texts={q[i] for i in ids}; blocked={i for i,p in enumerate(q) if p in texts}
    print('qa2',QA_HASH,'rows',len(q),'unique',len(set(q)),'duplicated texts',sum(n>1 for n in Counter(q).values()),'old rows',len(ids),'plus duplicate siblings',sorted(blocked-ids),'excluded total',len(blocked))
    for name in NAMES:
        p=DEV_DATA/f'1_{name}_judgement.json'
        print('OLD ONLY',name,p.stat().st_size,sha(p))
if __name__=='__main__':
    main()
