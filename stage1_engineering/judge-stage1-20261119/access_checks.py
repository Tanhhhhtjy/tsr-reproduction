"""Read-only checks of the configured local estate, without credential values."""
from assets import ROOT,HERE,ARCH,UP,SOURCE,sha
from pathlib import Path
import json
import os
import shutil
import subprocess
from urllib.parse import urlsplit
def run(cmd):
    a=subprocess.run(cmd,capture_output=True,text=True)
    print('command',cmd,'exit',a.returncode,a.stdout.strip(),a.stderr.strip())
for root in [ROOT/'tsr-reproduction/models',Path('/mnt/kcl/tjy/models'),Path.home()/'.cache/huggingface/hub',
             Path('/mnt/data/models'),Path('/mnt/data/models_9963'),Path('/mnt/data/models_9964'),Path('/mnt/data/hf_cache')]:
    if not root.is_dir():print(root,'absent');continue
    matches=[p for p in root.iterdir() if p.name.lower() in {'m0','m1','mf1'} or 'tsr' in p.name.lower()]
    print(root,'TSR/checkpoint names at root',matches)
print('run code archival verification:')
mirror=next((ROOT/'tsr-pr1-20261113/dl').glob('*/experiments/tsr-best-cap2500-judge0-20261113'))
manifest=json.loads((mirror/'manifest.json').read_bytes())
names=manifest['files'];bad=[name for name,ref in names.items() if sha(ARCH/name)!=ref['sha256']]
print('archived source commit',manifest['source_commit'],'verified published files',len(names),'mismatches',bad)
if bad or sha(UP)!=SOURCE['third_party/TSR/tsr/self_generate_vllm_all_iterJudge.py']:raise ValueError('archive mismatch')
run(['scontrol','show','partition','dev','-o'])
# No new cluster credentials are created or alternate tunnels opened.
print('existing scheduler/transport binaries',{k:shutil.which(k) for k in ('sinfo','kubectl','qzcli','rjob')})
for k in ('KUBECONFIG','KUBERNETES_SERVICE_HOST','JUDGE_API_KEY','JUDGE_BASE_URL'):
    print(k,'set',bool(os.getenv(k)))
run(['curl','--noproxy','','--proxy','http://127.0.0.1:18080','--max-time','8','-sS','-o','/dev/null','-w','HTTP %{http_code}','https://api.openai.com/v1/models'])
