import hashlib
import json
import sys
from pathlib import Path
W=Path(__file__).resolve().parents[1]
B=W.parent/'judge-b1-20261123'
F=B/'formal'
D=B/'position-diagnosis'
sys.path.insert(0,str(B/'src'))
sys.path.insert(1,str(F/'src'))
from common import MODEL,BASE,SEED,sha,read_rows
def read(path):return json.loads(path.read_bytes())
def save(name,record):
    with (W/'preflight'/name).open('x') as f:
        json.dump(record,f,indent=2,ensure_ascii=False,allow_nan=False)
        f.write('\n')
def band(item):
    a,b=len(item['response_1']),len(item['response_2'])
    if 5*abs(a-b)<=max(a,b): return 'near'
    return 'far_long' if ((a>b)==(item['preference_strength']<0)) else 'far_short'
