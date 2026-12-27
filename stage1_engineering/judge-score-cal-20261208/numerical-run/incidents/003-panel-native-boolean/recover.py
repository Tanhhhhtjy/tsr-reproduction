"""CPU-only completion from sealed endpoints following the bool serialization failure."""
from pathlib import Path
import os,sys,time,shutil,json,subprocess
from importlib.util import spec_from_file_location,module_from_spec
inc=Path(__file__).resolve().parent
root=inc.parents[1]
sys.path.insert(0,str(root/'src'))
from paths import *
import numpy as np
assert os.environ['CUDA_VISIBLE_DEVICES']==''
def as_native(x):
    if isinstance(x,np.generic):
        return x.item()
    raise TypeError(type(x).__name__)
def json_safe_save(p,v):
    save(p,json.loads(json.dumps(v,default=as_native,allow_nan=False)))
def preserve(f):
    old=inc/'prior'/f
    if (RUN/f).exists() and not old.exists():
        old.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(RUN/f,old)

def main():
    spec()
    for f in ('fit','kernelcheck','cold','drift'):
        assert read(RUN/'training'/f/'result.json')['protocol']==PIN
    ledger_hash=filehash(RUN/'resource-ledger.json')
    # Await the first independent terminal observer, keeping earlier stage receipts intact.
    while not (RUN/'checks/terminal-independent.json').is_file() or '## 独立终核' not in (RUN/'REPORT.md').read_text():
        if (RUN/'checks/terminal-verification-error.json').is_file():raise RuntimeError('terminal audit has reported an error')
        time.sleep(4)
    s=read(RUN/'summary.json')
    assert s['terminal'] and s['formal_steps']==1277
    assert all('local_error' not in read(RUN/'stages'/('endpoint-'+name+'.json'))['result'] for name in ['closed-base','closed-terminal','closed-raw-D','closed-Cal-D','public-terminal','pool-terminal'])
    for f in ('summary.json','REPORT.md','progress.json','eta.json','resource-ledger.json','checks/terminal-independent.json','checks/commands-and-evidence.json','checks/independent-panel-gates.json','checks/independent-panel-replay.json','checks/panel-raw-hashes.json','panels/directions.json','stages/terminal.json','panels/closed.json','stages/evaluated-closed.json','logs/panel_reduce.log'):
        preserve(f)
    assert s['panels']['closed']['status']=='INCOMPLETE'
    assert 'is not JSON serializable' in (RUN/'logs/panel_reduce.log').read_text()
    assert read(RUN/'checks/closed-directions-integrity.json')['count']==3072
    test=inc/'serializer-fixture.json'
    json_safe_save(test,{'t':np.bool_(True),'f':np.bool_(False),'n':np.int64(7),'value':np.float64(.25)})
    assert read(test)=={'t':True,'f':False,'n':7,'value':.25}
    try:as_native(object())
    except TypeError:pass
    else:raise AssertionError('unexpected type accepted')
    from reporting import write_report,recount
    write_report('cpu-recovery',dict(next='sealed closed CPU re-reduction, independent panel accounting',reason='NumPy scalar boolean normalization only'))
    import panel_reduce
    panel_reduce.save=json_safe_save
    panel_reduce.main('closed')
    assert read(RUN/'panels/closed.json')['status'] in ('PASS','FAIL','MODEL_INSTRUMENT_FAIL','INCOMPLETE')
    recount();write_report('evaluated-closed',dict(status=read(RUN/'panels/closed.json')['status'],next='independent terminal check'))
    raw={};pins={};n={}
    for panel in ['closed','public','pool']:
        assert 'error' not in read(RUN/'panels'/(panel+'.json'))
        raw.update(read(RUN/'panels'/(panel+'-directions.json')))
        pins.update(read(RUN/'checks'/(panel+'-raw-hashes.json')))
        n[panel]=read(RUN/'checks'/(panel+'-directions-integrity.json'))['count']
    assert n==dict(closed=3072,public=552,pool=105) and len(pins)==3729
    save(RUN/'panels/directions.json',raw)
    save(RUN/'checks/panel-raw-hashes.json',pins)
    save(RUN/'checks/independent-panel-replay.json',dict(verified_panels=n,all_complete=True,count=len(pins),hash=filehash(RUN/'checks/panel-raw-hashes.json'),protocol=PIN))
    import independent_science
    independent_science.independent_panels()
    mod=spec_from_file_location('terminal_rules',V/'src/rules.py');ref=module_from_spec(mod);mod.loader.exec_module(ref)
    states={k:read(RUN/'panels'/(k.lower()+'.json'))['status'] for k in ('CLOSED','PUBLIC','POOL')}
    recount()
    write_report('terminal',dict(route=ref.evaluation_route(states),panels=states,next=None),True)
    from finish import summarize
    summarize()
    assert filehash(RUN/'resource-ledger.json')==ledger_hash
    save(inc/'resolution.json',dict(protocol=PIN,reason='archived closed-panel CPU scalar boolean required native JSON encoding',recovery_sha256=filehash(__file__),scientific_reducer_sha256=filehash(SRC/'panel_reduce.py'),counts=n,repeated_model_requests=0,additional_gpu_seconds=0,fit_steps=1277,route=read(RUN/'summary.json')['route']))
    subprocess.run([sys.executable,'-B',str(RUN/'checks/render-panel-report.py')],check=True)
if __name__=='__main__':main()
