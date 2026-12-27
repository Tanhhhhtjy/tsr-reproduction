"""Rebuild to a temporary tree under this directory. Read the original inputs only."""
from pathlib import Path
import subprocess,os,sys,hashlib,shutil,tempfile
root=Path(__file__).resolve().parents[1]
def sha(x):return hashlib.sha256(x.read_bytes()).hexdigest()
env=dict(os.environ,CUDA_VISIBLE_DEVICES='',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
with tempfile.TemporaryDirectory(dir=root,prefix='.replay-')as out:
 P=Path(out)
 for name in ['judge-stage1-20261119']+['dream-'+q+'-20261216'for q in ['fresh','opportunity','history-read','pair-shift']]:
  (P/name).symlink_to(root.parent/name,target_is_directory=True)
 target=P/'result'
 (target/'checks').mkdir(parents=True)
 shutil.copytree(root/'src',target/'src')
 for task in ['training','endpoints','new','robust','quality','check_pairs','verify','summary']:
  subprocess.run([sys.executable,'-IB',str(target/'src'/(task+'.py'))],check=True,cwd=target,env=env,stdout=subprocess.DEVNULL)
  print('OK',task,flush=True)
 expected=['summary.json']+sorted('checks/'+p.name for p in (root/'checks').glob('*.json'))
 assert len(expected)==1+len(list((target/'checks').glob('*.json')))
 for name in expected:assert sha(root/name)==sha(target/name),name
 print('MATCH',len(expected),'files, summary sha256',sha(root/'summary.json'))
