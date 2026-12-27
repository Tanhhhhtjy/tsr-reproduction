"""Project-relative immutable inputs and deterministic JSON serialization."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUN = Path(__file__).resolve().parents[1]
EV = RUN / 'evidence'
ENG = ROOT / 'engineering'
VIS = ENG / 'judge-visibility-probe-20261129'
SELF = ENG / 'judge-qwen-self-20261130'
CAL = ENG / 'judge-qwen-cal-20261130'
OLD = ENG / 'judge-correctness-interface-20261130'
MECH = CAL / 'arithmetic-mechanism'
FAMILIES = ('add', 'subtract', 'remainder', 'gcd', 'conjunction', 'interval')
SEED = 20261202
def read(p):
    return json.loads(p.read_bytes())
def put(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as fp:
        for b in iter(lambda:fp.read(4<<20),b''):h.update(b)
    return h.hexdigest()
def rel(p):
    return str(p.relative_to(ROOT))
