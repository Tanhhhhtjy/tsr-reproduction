"""Audit archived per-shard token totals. No inference and no conversion from tokens into wall time."""
from pathlib import Path
from collections import Counter
import hashlib,json,os,sys
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];B=R.parent/'judge-stage1-20261119/rebuild'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def main():
    m=B/'run-files-sha256.json';assert sha(m)=='ed9897d87870665353022009ee84e545c7b39a437a09f8c8ef934d04ac5448aa'
    inv=read(m);gen=B/'src/frozen/src/tsr_shard.py';chain=B/'src/run_chain.py'
    assert sha(gen)=='0a566964842310b48d0ed779c1f10bc6f1cf716130cfa89d9912099c0ee8de93'
    code=gen.read_text();assert code.index('judgments = sr.generate_all_judgments(prompts, responses')<code.index('if a.extra_judge_input:')<code.index('judgments = sr.generate_all_judgments(prompts, extra_responses')
    for x in ("'iter1-past','gen',md/'M0'","'iter1-current','genjudge',md/'M1'",'extra=(pastresp,past)'):assert x in chain.read_text()
    fields=['input_tokens','output_tokens','requests']
    calls={x:Counter() for x in ['M0_write','M1_write','M1_on_M1','M1_on_M0']}
    paths={}
    for i in range(8):
        for path,kind,labels in [('rejected_response','gen',['M0_write']),('chosen_judgement','genjudge',['M1_write','M1_on_M1','M1_on_M0'])]:
            f='data/iter1/1_'+path+'.json.part'+str(i)+'.metrics.json'
            p=B/'run'/f;assert sha(p)==inv[f];paths[f]=inv[f]
            d=read(p);assert d['shard']==i and d['mode']==kind and d['prompts']==625
            for key,c in zip(labels,d['calls'],strict=True):
                assert c['requests']==4375 and c['max_tokens']==1024
                assert (c['temperature'],c['kind'])==((1,'response_generation') if key.endswith('write') else (0,'self_judge'))
                calls[key].update({k:c[k] for k in fields})
    assert calls['M1_write']['input_tokens']==calls['M0_write']['input_tokens']
    hist={'current':calls['M1_write']+calls['M1_on_M1'],'earlier':calls['M0_write']+calls['M1_on_M0']}
    u=read(R/'checks/fixed-seven.json')['all'];out={}
    for t,current,earlier,n in [('only_current',7,0,1447),('three_current',3,4,u['three_current']['mix']),('four_current',4,3,u['four_current']['mix']),('mixed',3.5,3.5,u['mixed']['mix']),('both',7,7,3965)]:
        z={k:(hist['current'][k]*current+hist['earlier'][k]*earlier)/7 for k in fields}
        z['answer_output']=(current*calls['M1_write']['output_tokens']+earlier*calls['M0_write']['output_tokens'])/7
        z['self_judge_output']=z['output_tokens']-z['answer_output']
        z['retained']=n
        z['total']=z['input_tokens']+z['output_tokens']
        z['output_per_retained']=z['output_tokens']/n;z['total_per_retained']=z['total']/n
        out[t]=z
    for k in ['input_tokens','output_tokens','answer_output','self_judge_output','total','requests','retained']:
        assert abs(out['mixed'][k]-(out['three_current'][k]+out['four_current'][k])/2)<1e-6
        if k!='retained':assert out['mixed'][k]*2==out['both'][k]
    diff={k:out['mixed'][k]/out['only_current'][k]-1 for k in out['mixed']}
    s=dict(script=sha(Path(__file__)),metrics=paths,generator=sha(gen),call_order=sha(chain),calls=calls,usage=out,change_mixed_vs_current=diff,
           interpretation='Uniform within seven historical slots. Ratio of sums. No claim of equal computation, throughput, GPU-hours, extra sampling, or training.')
    p=R/'checks/token-accounting.json'
    if not p.exists():p.write_text(json.dumps(s,sort_keys=True,indent=1)+'\n')
    assert read(p)==s
    print(calls,out['only_current'],out['mixed'],diff)
if __name__=='__main__':main()
