import subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
if __name__=='__main__':
    stage=sys.argv[1];assert stage in ('instrument','gate1')
    for arm in ('B0','L','PL'):
        if not (OUT/'checks'/f'{stage}-{arm}.json').exists():
            progress('loading '+stage,model=arm,step=0)
            subprocess.run([sys.executable,'-IBu',str(SRC/'model_eval.py'),stage,arm],check=True,cwd=OUT)
