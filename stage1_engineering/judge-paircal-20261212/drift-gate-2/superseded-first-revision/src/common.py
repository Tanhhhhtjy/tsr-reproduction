"""Read-only parent binding for the proposed PairCal Gate 2. No model import."""
from pathlib import Path
import hashlib, json, os
OUT=Path(__file__).resolve().parents[1]
P=OUT.parent
E=P.parent
ROOT=E.parent
RUN=P/'run'; S=RUN/'stages'; V=RUN/'verification'
EL=S/'eligibility'
PIN='f9553d964a0fe9988b91182672d3802cb13883c1020c24e9d25fe108a6012cd7'
DEC=ROOT/'analysis/judge-paircal-20261212/DRIFT_GATE_DECISION.md'
DEC_SHA='dcdcb8b4136e4c30b6e8388e5c9fe14ef3fede42a56f0e0bf44d48289919a2cb'
SAFE=E/'judge-score-cal-20261208/safety-revision-2/schedule-mask.json'
PROG=E/'judge-verify-cal-20261207/data/train-pairs.json'
def must(ok,why='invalid binding'):
    if not ok:raise ValueError(why)
def h(b):return hashlib.sha256(b).hexdigest()
def digest(p):
    hh=hashlib.sha256()
    with p.open('rb') as fp:
        for chunk in iter(lambda:fp.read(2**20),b''):hh.update(chunk)
    return hh.hexdigest()
def rd(p):return json.loads(p.read_bytes())
def line(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n'
def encode(x):return (json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
def rel(p):return str(p.relative_to(ROOT))
def immutable(f,b):
    p=OUT/f
    must(p.resolve().is_relative_to(OUT))
    if p.exists():must(p.read_bytes()==b,'sealed mismatch: '+f)
    else:
        with p.open('xb') as fp:fp.write(b)
    if f.startswith('private/'):os.chmod(p,0o600)
def seal(f,v):immutable(f,encode(v))
def base():
    must(digest(P/'protocol.json')==PIN and digest(DEC)==DEC_SHA)
    base=rd(P/'protocol.json')
    must(base['status']=='FROZEN' and base['fit']['steps']==1277)
    stop=rd(P/'summary.json')
    must(stop['status']=='STOP_D0_ZERO_FIT' and stop['formal_fits']==stop['formal_steps']==0)
    must(rd(S/'drift/result.json')['route']==stop['status'])
    must(digest(EL/'plan.json')=='5ae4bd43c068e341a7624a9803e0f8b5b5de79329ffd46218386ce2b90bfd649')
    return base
def frozen(p):
    must(base_pins[rel(p)]==digest(p),str(p));return rd(p)
base_pins=base()['pins']

