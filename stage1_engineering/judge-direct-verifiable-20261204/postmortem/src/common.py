from pathlib import Path
import sys,json,os
P=Path(__file__).resolve().parents[1]
S=P.parent
RUN=S/'resume/run'
sys.path.insert(0,str(S/'resume/src'))
from shared import sha,read,seal,write,utc,BASE,PY,ENV,layout_hash,PIN
