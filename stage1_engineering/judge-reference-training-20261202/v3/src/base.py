import hashlib
import json
from pathlib import Path

V = Path(__file__).resolve().parents[1]
OLD = V.parent
ENG = OLD.parent
ROOT = ENG.parent
PILOT = ENG / 'judge-open-taxonomy-20261203/pilot'
CAL = ENG / 'judge-qwen-cal-20261130'
P = V / 'private'
E = V / 'proofs'

def h(s):
    return hashlib.sha256(s.encode() if isinstance(s,str) else s).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20), b''):
            digest.update(chunk)
    return digest.hexdigest()

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+'\n')

def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]

def jl(path, rows):
    path.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rows))

def priority(tag, uid):
    return h('20261203/reference-v3/'+tag+'/'+uid)
