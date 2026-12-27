from pathlib import Path
import hashlib
import json
import sys
import unicodedata

OUT = Path(__file__).resolve().parents[1]
ROOT = OUT.parents[1]
S1 = ROOT / 'engineering/judge-stage1-20261119'
MODEL = S1 / 'rebuild/run/models/M1'
S1H = S1 / 'formal/holdout.json'
H2H = ROOT / 'analysis/judge-lc-posthoc-20261120/full-rows.json'
PROTOCOL = ROOT / 'writing/superaris/judge-calibration-20261121/calibration-prereg-v1.md'
PINS = {S1H:'0a1b674a57840314469cccdeaf2afd4bb6b371fde1790b333e4fd15bd0033f81',
        H2H:'061285f33eb5c877996a906987fa399f5b74f7265f44c339f6d3681dfb28474b',
        PROTOCOL:'213c245b2a30a500026effb68fbd160917e4e76f6f0099a67256a5f78e313469'}
sys.path.insert(0,str(S1))

def read(p):
    return json.loads(p.read_bytes())

def save(p,d):
    p=OUT/p
    assert p.resolve().is_relative_to(OUT)
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(d,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=2)+'\n')
    tmp.replace(p)

def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

def filehash(p):
    with p.open('rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(4<<20),b''):
            h.update(chunk)
    return h.hexdigest()

def norm(s):
    return ''.join(unicodedata.normalize('NFKC',s).split())

def check_pins():
    assert all(filehash(p)==h for p,h in PINS.items())

def bucket(n):
    return sum(n>v for v in (512,768,1024))
