import ast,collections,gzip,math,sys
from fractions import Fraction
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from driver import budget,next_action
from phase_route import guard
from weights import bucket,balanced
from recipe import margin_penalty,pair_objective,replay_term
import torch
def run():
    isolate('dry')
    for p in SRC.glob('*.py'):ast.parse(p.read_bytes())
    shared=load(OUT/'checks/shared.json');pin(OUT/'checks/weights.json',shared['weights'])
    frozen=load(OUT/'checks/weights.json');scheduled=load(B/'schedule.json')['train_pair_order'];selected=set(scheduled)
    counts=collections.Counter();cols={}
    with gzip.open(B/'sources/preference.jsonl.gz','rb') as f:
        for i,line in enumerate(f):
            if i not in selected:continue
            row=json.loads(line);assert row['split']=='train'
            a,b=map(len,[row['response_1'],row['response_2']])
            if row['preference_strength']>0:a,b=b,a
            diff=abs(a-b);tag='near' if 5*diff<=max(a,b) else ('1-150','151-500','501+')[int(diff>150)+int(diff>500)]
            sign='long' if a>b else 'short' if a<b else 'equal'
            counts[tag,sign]+=1;cols[i]=(a,b,tag,sign)
    mass=collections.defaultdict(Fraction)
    assert [r['row'] for r in frozen['rows']]==scheduled
    for r in frozen['rows']:
        a,b,g,s=cols[r['row']]
        assert (a,b,g,s)==(r['chosen_chars'],r['rejected_chars'],r['bucket'],r['direction'])
        n=counts[g,s];m=sum(v for (k,_),v in counts.items() if k==g)
        w=Fraction(r['num'],r['den'])
        assert w==(1 if g=='near' or m==n else Fraction(m,2*n))
        mass[g,s]+=w
    assert sum(mass.values())==5108
    for tag in ['1-150','151-500','501+']:assert mass[tag,'long']==mass[tag,'short']
    assert bucket(100,80)=='near' and bucket(100,79)=='1-150'
    for gap,tag in [(150,'1-150'),(151,'151-500'),(500,'151-500'),(501,'501+')]:assert bucket(1,1+gap)==bucket(1+gap,1)==tag
    assert balanced({'1-150':{'short':5}})['1-150']['short']==1
    assert bucket(len('甲🙂'*50),80)=='near'
    u=torch.tensor(2.,requires_grad=True);v=torch.tensor(-1.,requires_grad=True);y=-1
    a=margin_penalty(u,v,y);b=margin_penalty(v,u,-y)
    ga=torch.autograd.grad(a,(u,v));gb=torch.autograd.grad(b,(v,u))
    assert torch.equal(a,b) and all(torch.equal(x,z) for x,z in zip(ga,gb[::-1])) and ga[0]==-ga[1]
    for flow in ['L2','P','N','R']:
        lin=lineage(flow,'L2' if flow=='R' else None)
        calls=[]
        def fake():
            calls.append(1);return torch.tensor(3.)*lin['replay_weight']
        ce=[torch.tensor(2.),torch.tensor(6.)];pair,extra=pair_objective(ce,[u,v],y,.75,lin['objective'])
        replay=replay_term(lin['replay_weight'],fake)
        mixed=pair*lin['verdict_weight']+(0 if replay is None else replay)
        expected=(4+(math.log1p(math.exp(1.5)) if flow=='P' else 0))*.75*(.6 if flow=='R' else .8)+3*({'R':.4,'N':0}.get(flow,.2))
        assert math.isclose(mixed.item(),expected,abs_tol=2e-6) and len(calls)==int(flow!='N')
    s=dict(arms={},fits=['O','L'],history=[])
    assert budget(s)['fits_started']==2 and budget(s)['gpu_hours_used']==shared['imported_gpu_hours']
    def data(**changes):
        d=dict(short_ok=65,long_ok=146,near_ok=49,agree=232,gain_lo=.001,min_z=.5,mean_z=.9,low_n=0,low_errors=0,low_flips=0)
        d.update(changes);d['ok']=d['short_ok']+d['long_ok'];return d
    def branch(d,**kw):return s|dict(arms={'L2':{'dev':d,**kw}},fits=['O','L','L2'])
    cases=[]
    def test(st,expected):
        result=next_action(st);assert result==expected,(result,expected);cases.append(result)
    test(s,['FIT_PUBLIC','L2'])
    test(branch(data(short_ok=64,agree=230)),['FIT_PUBLIC','N'])
    test(branch(data(near_ok=48)),['FIT_PUBLIC','N'])
    test(branch(data(long_ok=145)),['FIT_PUBLIC','N'])
    test(branch(data(agree=231)),['FIT_PUBLIC','P'])
    test(branch(data(gain_lo=0)),['GROUP_MECHANISM_REVIEW','L2 gain or instrument only; fourth fit unspent'])
    test(branch(data(min_z=.49)),['GROUP_MECHANISM_REVIEW','L2 gain or instrument only; fourth fit unspent'])
    test(branch(data()),['GEN_GUARD','L2'])
    test(branch(data(low_n=80,low_flips=51,low_errors=60)),['MEASURE_SELECTIVE','L2'])
    def ret(lo,pt,hi):return {k:dict(lo=lo,point=pt,hi=hi,empty_gain_lo=0,refusal_gain_lo=0) for k in ('IFEval','GSM8K')}
    loss=ret(-.13,-.11,-.08);good=ret(-.05,0,.05)
    test(branch(data(),retention=loss),['REGISTER_REPAIR','L2'])
    test(branch(data(),retention=loss)|dict(repair_parent='L2'),['FIT_PUBLIC','R'])
    test(branch(data(),retention=good),['SEAL','L2'])
    test(branch(data(),retention=good)|dict(sealed='L2'),['PUBLIC_TRANSFER','L2'])
    test(branch(data(),retention=ret(-.09,-.04,.04)),['GROUP_FRONTIER_REVIEW','L2 generation inconclusive'])
    both=branch(data(short_ok=62));both['fits'].append('N');both['arms']['N']={'dev':data(),'retention':loss}
    test(both,['GROUP_FRONTIER_REVIEW','N generation loss'])
    assert guard(s,budget(s)|dict(fits_started=4))[0]=='BLOCK_SHARED'
    assert guard(s,budget(s)|dict(next_gpu_hours=39))[0]=='BLOCK_SHARED'
    for p in [FIRST/'summary.json',OLD/'public.json',W/'cache'/'test-never-create']:
        try:open(p,'a')
        except PermissionError:pass
        else:raise AssertionError('out-of-scope writable')
    put(OUT/'checks/dry-run.json',dict(passed=True,train_rows=5108,weight_file=sha(OUT/'checks/weights.json'),weighted_mass={str(k):str(v) for k,v in mass.items()},each_row_independently_verified=True,global_mean='1',mirror_margin=a.item(),P_mirrored_gradient=[x.item() for x in ga],N_replay_calls=0,N_verdict_weight=.8,real_initial_budget=budget(s),routing_cases=cases,write_scope_verified=True,source_hashes={p.name:sha(p) for p in SRC.glob('*.py')},api_calls=0))
if __name__=='__main__':run()

