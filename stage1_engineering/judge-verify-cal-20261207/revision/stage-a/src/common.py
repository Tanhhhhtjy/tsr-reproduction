from pathlib import Path
import sys,os
P=Path(__file__).resolve().parents[1]
REV=P.parent
PARENT=REV.parent
ENG=PARENT.parent
ROOT=ENG.parent
HIST=ENG/'judge-verify-then-score-20261206'
BASE=ENG/'judge-visibility-probe-20261129/assets/qwen'
SRC=ENG/'judge-direct-verifiable-20261204/resume/src'
sys.path.insert(0,str(SRC))
from shared import read,sha,digest,write,seal,utc,layout_hash,ENV,PY,EOS
CAP=192
def package_pin():
    frozen=read(REV/'freeze.json')
    actual=sha(REV/'protocol.json')
    assert actual==frozen['protocol'] and sha(P/'protocol-draft.json')==actual
    return actual
