from paths import *
from reporting import write_report,recount
from supervisor import pool
from tasks import tasks
import subprocess
def cpu(script,*args):
    with (RUN/'logs'/(script+'.log')).open('a') as out:
        subprocess.run([str(PY),'-B',str(SRC/(script+'.py')),*args],stdout=out,stderr=subprocess.STDOUT,check=True)
def main():
    cpu('panel_inputs')
    raw=spec()['model']['base_manifest_sha256'];term=RUN/'fit/terminal-adapter';cal=ENG/'judge-qwen-cal-20261130/formal/checkpoints/1277'
    thescore=filehash(term/'adapter_model.safetensors');assert thescore==read(RUN/'training/fit/result.json')['adapter']
    original=spec()['model']['control_cal_adapter'];assert filehash(cal/'adapter_model.safetensors')==original
    inputs=[('closed-base','held-free',raw,None,192),('closed-terminal','held-free',thescore,term,192),('closed-raw-D','held-direct',raw,None,10),('closed-Cal-D','held-direct',original,cal,10),('public-terminal','public-bank',thescore,term,192),('pool-terminal','pool-bank',thescore,term,192)]
    errors={}
    for s,d,model,path,cap in inputs:
        try:
            cfg=tasks(s,d,[1],model=model,adapter=str(path) if path else None,full=True,cap=cap,context=4096,worker='eval_worker.py')
            pool(s,cfg)
            result=dict(next='seal all panel receipts before label join',directions=len(cfg['groups']),model=model)
        except (OSError,ValueError,RuntimeError,AssertionError,subprocess.SubprocessError) as exc:
            errors[s]=dict(category=type(exc).__name__,error=str(exc))
            result=dict(endpoint=s,local_error=errors[s],next='measure remaining independent endpoints')
        recount();write_report('endpoint-'+s,result)
    all_rows={};pins={};verified={}
    for panel in ('closed','public','pool'):
        unavailable={k:v for k,v in errors.items() if k.startswith(panel+'-')}
        try:
            if unavailable:raise ValueError('incomplete endpoints')
            cpu('panel_reduce',panel)
            all_rows.update(read(RUN/'panels'/f'{panel}-directions.json'))
            pins.update(read(RUN/'checks'/f'{panel}-raw-hashes.json'))
            verified[panel]=read(RUN/'checks'/f'{panel}-directions-integrity.json')['count']
        except (OSError,ValueError,RuntimeError,AssertionError,subprocess.SubprocessError) as exc:
            save(RUN/'panels'/(panel+'.json'),dict(status='INCOMPLETE',endpoints=unavailable,error=str(exc)))
        recount();write_report('evaluated-'+panel,dict(status=read(RUN/'panels'/(panel+'.json'))['status'],next='measure remaining panels and freeze route'))
    save(RUN/'panels/directions.json',all_rows)
    save(RUN/'checks/panel-raw-hashes.json',pins)
    save(RUN/'checks/independent-panel-replay.json',dict(verified_panels=verified,all_complete=len(verified)==3,count=len(pins),hash=filehash(RUN/'checks/panel-raw-hashes.json'),protocol=PIN))
    cpu('independent_science','panels')
    from importlib.util import spec_from_file_location,module_from_spec
    spec_r=spec_from_file_location('evaluation_rules',V/'src/rules.py');rule=module_from_spec(spec_r);spec_r.loader.exec_module(rule)
    count={s:read(RUN/'panels'/(s.lower()+'.json'))['status'] for s in ('CLOSED','PUBLIC','POOL')}
    recount();write_report('terminal',dict(route=rule.evaluation_route(count),panels=count,next=None),True)
if __name__=='__main__':main()
