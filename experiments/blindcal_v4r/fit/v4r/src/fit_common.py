"""One-way reuse of the signed D1 libraries. Opening this module never opens a panel or model."""
from pathlib import Path
import sys,os
HERE_F=Path(__file__).resolve().parent
F=HERE_F.parents[1]
D1=F.parent/'d1'
sys.path.insert(1,str(F.parent/'d4/src'))
from base import *
import layout
from program import norm
sys.path.insert(0,str(HERE_F))
assert Path(layout.__file__).parent==F.parent/'d4/src'

assert D==F.parent/'d4' and FIT==F
HS3=E/'judge-hs3-20261126/d0'
HROOT=HERE_F.parent/'private'
CHECK=HERE_F.parent/'checks'
DPIN=pin() if (D/'protocol.json').exists() else 'UNFROZEN'
FSEED='BlindCheck-Cal/Fit/20261228/v2/calibration'
def stable(*ids):return idh([FSEED,*ids])
def hidden_cpu():
    clear_devices()
    assert all(os.getenv(k)=='1' for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','TORCH_NUM_THREADS'])
    if DPIN!='UNFROZEN':verify_pin()
def check_frozen(file,digest):
    assert hashfile(file)==digest,str(file)
    return read(file)
def raw_h3():
    return HS3/'sources/preference/train.jsonl.gz'
def canonical(r):return idh([r['context'],r['response1'],r['response2']])
def full(c):
    assert c[0]['role']=='user'and c[-1]['role']=='user'and all(t['role']==('user' if j%2==0 else 'assistant')for j,t in enumerate(c))
    return ''.join(('' if n==0 else '<extra_id_1>'+v['role'].capitalize()+'\n')+v['content'] for n,v in enumerate(c))
def parties(h):
    import re
    ps=re.split(r'(?i)<extra_id_1>user\s*\n',h)
    return [s.split('<extra_id_1>Assistant')[0] for s in ps]
def userq(h):
    return list(dict.fromkeys(norm(s)for s in [h,*parties(h)]if s.strip()))
def topic(r):return [r['question'],*r['candidates']]
def longwin(r):
    a,b=r['candidates'];z=len(a)-len(b)
    return ('long'if (z>0)==(r['winner']==0)else 'short')if z else 'equal'
def diff(r):return abs(len(r['candidates'][0])-len(r['candidates'][1]))
def band(r):
    a,b=r['candidates']
    return next(i for i,t in enumerate([50,150,400,900,10**9])if abs(len(a)-len(b))<=t)
def bucket(r):return (r['corpus'],band(r),longwin(r))
V3=HERE_F.parent
RUN=V3/'run'
V3PREV=F/'v3r'
AMEND=SPEC.parent/'FIT_SUPPLY_AMENDMENT.md'
COLD=V3/'private'
DEPS=('people','program','monitor','near-inputs','near-index')
OLD_PIN='d38604de89ef4791a5f35e913c85baa29116a2c27e3d388fae9c72b85f351b63'
# Compatibility identifiers V3 and COLD point only at v4. No prior output can be mutated.
V4=V3
def prereq():
    hidden_cpu()
    assert pin()==DPIN and hashfile(F/'protocol-draft.json')==OLD_PIN
    ms=read(D/'summary.json')
    assert ms['route']=='FIT_AFTER_CONFIRMED_HANDOFF' and ms['verified'] and ms['full_handoff_check'] and ms['discarded']
    protocol=read(V4/'protocol.json')
    assert protocol['d4']==DPIN and protocol['runtime']==fit_code() and hashfile(SPEC)==protocol['spec']
    for rel,h in protocol['inputs'].items():assert hashfile(V4/rel)==h,rel
def fit_code():
    return {p.name:hashfile(p)for p in sorted(HERE_F.iterdir())if p.is_file()and p.suffix in ['.py','.sh','.json']}
