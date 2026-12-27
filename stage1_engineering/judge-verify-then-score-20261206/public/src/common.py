from pathlib import Path
import sys,os,json,hashlib
P=Path(__file__).resolve().parents[1]
CLOSED=P.parent
ENG=CLOSED.parent
ROOT=ENG.parent
OLD=ENG/'judge-direct-verifiable-20261204'
RUN=OLD/'resume/run'
VIS=ENG/'judge-visibility-probe-20261129'
SELF=ENG/'judge-qwen-self-20261130'
BASE=VIS/'assets/qwen'
SRC=OLD/'resume/src'
sys.path.insert(0,str(SRC))
from shared import read,sha,digest,write,seal,utc,layout_hash,ENV,PY,EOS
CAP=192
REVISED='Assess only the target. In at most four short lines, check its claims, calculations, and final answer step by step against the question. Give a low score if the final result is wrong. Then on the final line write exactly: Score: <integer from 0 to 5>.'
ORIGINAL='Score only the target. Return exactly one line: Score: <integer from 0 to 5>.'
def package_pin():
    frozen=read(P/'freeze.json')
    assert sha(P/'protocol-draft.json')==frozen['protocol'] and sha(P/'plan.md')==frozen['plan']
    return frozen['protocol']
