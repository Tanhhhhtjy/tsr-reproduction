from pathlib import Path
import sys
SRC=Path(__file__).resolve().parent
OUT=SRC.parent
FORM=OUT.parent/'formal'
PRE=OUT.parent/'preflight'
ENG=OUT.parents[1]
ROOT=ENG.parent
DEC=ROOT/'analysis/judge-strategy-20261126/PREFIX_INTERVENTION.md'
SAMPLE=ENG/'judge-continuous-20261123/cot/sample.json'
sys.path.insert(0,str(PRE/'src'))
import workspace as ws
from workspace import load,sha,pin,key,env,dump,seal,PY
ws.OUT=OUT

def cellpath(case,order,f):
    return OUT/'cells'/case/(order+'-'+f+'.json')

def counts_of_starts():
    return list((OUT/'journal').glob('*.json'))
