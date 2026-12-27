"""Select an unoccupied UUID for the authorized no-forward weight-residency check."""
import subprocess,os,sys,json,time
from pathlib import Path
root=Path(__file__).resolve().parents[1];e=root/'evidence'
assert (e/'qwen-acquisition.json').is_file()
def q(args):return subprocess.check_output(['nvidia-smi',args,'--format=csv,noheader,nounits'],text=True).strip().splitlines()
free=q('--query-gpu=index,uuid,name,memory.free');pids=q('--query-compute-apps=gpu_uuid,pid')
eligible=[g.split(', ')[1] for g in free if 'A800' in g and int(g.split(', ')[-1])>=38500 and not any(s.startswith(g.split(', ')[1]+', ') for s in pids)]
if not eligible:
    (e/'no-free-gpu.json').write_text(json.dumps(dict(ts=time.time(),inventory=free,procs=pids)))
    raise SystemExit('No free A800 for residency check')
env={**os.environ,'CUDA_DEVICE_ORDER':'PCI_BUS_ID','CUDA_VISIBLE_DEVICES':eligible[0],'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1','OMP_NUM_THREADS':'1','TOKENIZERS_PARALLELISM':'false'}
proc=subprocess.run([str(root.parent/'judge-stage1-20261119/rebuild/env/bin/python'),'-IB',str(root/'src/check_files_gpu.py')],env=env)
raise SystemExit(proc.returncode)
