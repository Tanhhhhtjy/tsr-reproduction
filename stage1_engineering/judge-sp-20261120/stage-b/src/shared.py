"""Read-only inputs and immutable, local Stage-B artifacts."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

B = Path(__file__).resolve().parents[1]
A = B.parent
ROOT = A.parents[1]
POST = ROOT / 'analysis/judge-lc-posthoc-20261120'
LC = A.parent / 'judge-lc-20261120'
S1 = A.parent / 'judge-stage1-20261119'
PROTOCOL = ROOT / 'analysis/judge-sp-20261120/protocol.json'
HOLD = LC / 'holdout.json'
FULL = POST / 'full-rows.json'
MODEL = S1 / 'rebuild/run/models/M1'
LOCK_SHA = '2210dfe816cc55b148d258db99ea776d1b73ea84c80adc1f2a85c4aa4d1c7675'
HOLD_SHA = '173525b666c7f8f6ea6a4e4d4a813d4dac283307bb450936f0df57e821a784ee'
FULL_SHA = '061285f33eb5c877996a906987fa399f5b74f7265f44c339f6d3681dfb28474b'
ARMS = ('default','raw_j1','j1_lc')
sys.path[:0] = [str(A/'src'), str(S1)]
from stage_a import save, digest, aligned, PROTOCOL_HASH
from calibrate import winner
import blind
import j1

def check(cond, detail):
    if not cond:
        raise ValueError(detail)

def read(path):
    return json.loads(path.read_bytes())

def sha_text(text):
    return sha256(text.encode()).hexdigest()

def rel(path):
    return str(path.relative_to(ROOT))

def pins():
    check(digest(PROTOCOL) == PROTOCOL_HASH and digest(A/'lambda.json') == LOCK_SHA, 'protocol/lock pin')
    lock = read(A/'lambda.json')
    v = read(A/'verification.json')
    check(v['passed'] and v['lambda_json_sha256'] == LOCK_SHA and
          v['locked_exact'] == lock['lambda_exact'] and lock['status'] == 'LOCKED', 'Stage-A verification')
    return lock

def exact_mean(values):
    return sum(map(Fraction,values), Fraction()) / len(values)
