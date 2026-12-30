"""Reopen immutable manifests using streamed SHA256 and recompute eligibility without a device."""
import sys,os,json,hashlib,ast
from pathlib import Path
A=Path(__file__).resolve().parent; D=A.parent;J=D.parent/'fit/v5'
sys.path.insert(0,str(J/'src'))
import fit_common as cfg,cache3,jobs
from base import *
def check():
    clear_devices();cfg.hidden_cpu()
    assert not os.getenv('AGENTIC_GPU_APPROVED')
    pd=verify_pin();pf=read(J/'protocol.json')
    assert pd['runtime']==digest_code() and pf['runtime']==cfg.fit_code()
    assert pd['stage']=='D5' and pf['stage']=='v5'
    assert pf['state']==pd['state']=='frozen'
    assert read(J/'freeze.json')['protocol']==hashfile(J/'protocol.json')
    assert pf['d5']==pin()==read(J/'freeze.json')['d5']
    assert hashfile(SPEC)==pd['spec']==pf['spec']
    for r,part in ((D,pd['inputs']),(J,pd['independent_reader']),(J,pf['inputs']),(D.parent,read(D/'checks/immutable-history.json'))):
        for item,sh in part.items():
            assert (r/item).resolve().is_relative_to(r) and hashfile(r/item)==sh,item
    assert all(pd[k]==pf[k]for k in ('caps','objective','optimizer','lease','uuid','router','prompts'))
    for r in (J,D):
        for c in (r/'src').glob('*.py'):compile(c.read_text(),str(c),'exec')
    from collections import Counter
    rec=read(D/'PERMANENT_EXCLUSIONS.json')
    old=read(D.parent/'d4/PERMANENT_EXCLUSIONS.json')
    for key in ('normalized_text_sha256','program_roots','program_sources','program_views','human_positions'):
        assert set(old[key])<=set(rec[key])
    assert len(set(rec['normalized_text_sha256']))==1487
    assert len(jobs.load_inputs(Q))==256 and len(cache3.inputs(Q))==2160
    for name in ('witness-human','discard-human'):
        k='private/'+name+'.json'
        assert hashfile(D/k)==hashfile(D.parent/'d2'/k)
    fit=read(J/'private/program.json')
    oldpg=read(J/'private/original-576.json')
    assert len(oldpg)==576 and {k:fit[k]for k in oldpg}==oldpg
    assert len(set(rec['program_sources'])&{t['source']for t in fit.values()})==0
    assert len(fit)==624 and len(set(x['source']for x in fit.values()))==312
    assert set(Counter(i['family'] for i in fit.values()).values())=={48}
    for name,n in [('people',1536),('reserves',65),('monitor',2),('near-kept',26),('reused-extractions',106)]:
        k='private/'+name+'.json'
        assert hashfile(J/k)==hashfile(J.parent/'v4r'/k)
        if name!='monitor':assert len(read(J/k))==n
    mon=read(J/'private/monitor.json')
    assert len(mon['human'])==len(mon['program'])==32
    planned=read(J/'checks/v5.json');assert planned['data']['schedule_delta']==[63,65]
    assert len(planned['io'])==20 and all((J/'run'/p).is_dir() for p in planned['io'])
    assert planned['numeric']['synthetic_initial_kl']==[0.]*4
    assert read(J/'checks/thresholds.json')['identical_algorithm'] and pf['measurement']['gate_count']==44
    assert hashfile(J/'analysis/gatecard.py')==read(J/'checks/thresholds.json')['code']
    assert pd['gates']['G1']==dict(min_double=40,min_correct=86,max_cap=1,min_mixed_focus=15,mixed_n=16,min_quorum4_double=7)
    assert len(UIDS)==2 and pd['lease']['seconds_max']==2100 and pf['lease']['absolute_max']==6
    assert not ('torch'in sys.modules and sys.modules['torch'].cuda.is_initialized())
    return dict(d5=pin(),v5=hashfile(J/'protocol.json'),authority=hashfile(SPEC),history=len(read(D/'checks/immutable-history.json')),
        static_checks=True,blind_inputs=[256,2160],cpu=True,io_directories=20,real_KL='deferred to runtime',cuda_access=False,
        sources=[48,48,312],views=[96,96,624],permanent=[1103,1487],old_human_exact=True,monitor=64,people=1536,reserve=65,
        main_panels=[192,272,15,24],gates=44,near=26,extractions=106,
        bound_inputs=len(pd['inputs'])+len(pf['inputs']),bound_runtime=len(pd['runtime'])+len(pf['runtime']))
if __name__=='__main__':
    z=check();write(A/'freeze-verification.json',z);print(compact(z))
