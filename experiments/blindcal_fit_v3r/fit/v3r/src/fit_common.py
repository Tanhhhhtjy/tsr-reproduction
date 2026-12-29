"""One-way reuse of the signed D1 libraries. Opening this module never opens a panel or model."""
from pathlib import Path
import sys,os
HERE_F=Path(__file__).resolve().parent
F=HERE_F.parents[1]
D1=F.parent/'d1'
sys.path.insert(1,str(F.parent/'d2/src'))
from base import *
import layout, verify_work
from program import norm
sys.path.insert(0,str(HERE_F))
assert Path(layout.__file__).parent==HERE_F and Path(verify_work.__file__).parent==HERE_F

assert D==F.parent/'d2' and FIT==F
HS3=E/'judge-hs3-20261126/d0'
HROOT=F/'private'
CHECK=F/'checks'
DPIN='de216fcd77fb28067805c9efdffda7954426449dcf323f8877975a46dc008d80'
FSEED='BlindCheck-Cal/Fit/20261228/v2/calibration'
def stable(*ids):return idh([FSEED,*ids])
def hidden_cpu():
    clear_devices()
    assert all(os.getenv(k)=='1' for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','TORCH_NUM_THREADS'])
    assert pin()==DPIN
    verify_pin()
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
V3PREV=F/'v3'
AMEND=SPEC.parent/'FIT_SUPPLY_AMENDMENT.md'
COLD=V3/'private'
DEPS=('people','program','monitor','near-inputs','near-index')
OLD_PIN='d38604de89ef4791a5f35e913c85baa29116a2c27e3d388fae9c72b85f351b63'
def prereq():
    hidden_cpu()
    ms=read(D/'summary.json')
    ensure(ms['verified'] and ms['full_handoff_check'] and ms['route']=='FIT_AFTER_CONFIRMED_HANDOFF')
    assert hashfile(SPEC)=='964f6018f16e70e181d21595b8b97910f6852cba7829bbd30a895e76c6b5e314'
    assert hashfile(F/'protocol-draft.json')==OLD_PIN
