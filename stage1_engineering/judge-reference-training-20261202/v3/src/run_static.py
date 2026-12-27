"""Static only. Rebuild deterministic proof files with already staged blind keys."""
import os
import subprocess
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def main():
    python=ENG/'judge-stage1-20261119/rebuild/env/bin/python'
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',USE_TORCH='0',USE_TF='0',USE_FLAX='0',TOKENIZERS_PARALLELISM='false',TRANSFORMERS_VERBOSITY='error',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    proof=[]
    steps=['objectives','public_bank','packets','anchors','layout_proof','kl_proof','fixtures','review_proof']
    for step in steps:
        args=[str(python),'-IB','src/'+step+'.py']
        child=subprocess.run(args,cwd=V,env=env,capture_output=True,text=True)
        proof.append(dict(argv=args,exit_code=child.returncode))
        if child.returncode:
            print(child.stderr[-1200:],file=sys.stderr);raise SystemExit(child.returncode)
    save(E/'commands.json',dict(cwd=str(V),commands=proof,artifact_mode='static_CPU_and_fictional_fixtures_only',no_gpu=True,offline=True))
    for cmd in (['src/make_protocol.py'],['src/verify.py','--record'],['src/verify.py']):
        subprocess.run([str(python),'-IB',*cmd],cwd=V,env=env,check=True)
if __name__=='__main__':main()
