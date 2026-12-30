"""Offline fixture. No cuda inventory, no loading a model, no test-set inputs."""
from pathlib import Path
import sys, tempfile, ast, itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import cache3,fit_plan,reserve,operation,assemble3,jobs,coordinates,templates,audit_io,audit_sampling,guard,gates,truth,joint,verify
import torch
from safetensors.torch import save as serialize
from unittest.mock import patch
from contextlib import ExitStack
def io_check():
    ui=jobs.interface()
    stub=layout.key_note(ui,'8')
    assert templates.q_anchor(stub,'8') and not templates.q_anchor({**stub,'eos':False},'8')
    x='A test entry';y='A second test entry';q='CPU fixture only'
    block=layout.note(ui,ui.enc('Focus: Clarity.')+[151645])
    a=jobs.render(*ui.question(q));c=jobs.render(*ui.extract(x))
    b=dict(jobs.paired(ui,'test1','dry',U,q,[x,y],stub,[ui.enc(' 8'),ui.enc(' 5')]))
    o=dict(jobs.paired(ui,'test2','dry',U,q,[x,y],block))
    assert len(o)==len(b)==2
    items={T:{'q':a},V:{'c':c},U:{**b,**o},C:{},'reserve-01-extract':{}}
    scores={}
    for stem,inp in items.items():
        sig=cache3.make_batches(stem,inp)
        for gid,job in sig['batches'].items():
            d=cache3.RUN/'raw'/stem/gid
            directory=d;directory.mkdir(parents=True,exist_ok=True)
            records={}
            for i,k in enumerate(job['keys']):
                v=inp[k]
                output='8 = 8\nReference: 8' if stem==T else 'Listed: direct\nClaim: 8' if stem==V else 'Score A: 5\nScore B: 1'if i%2==0 else 'Score A: 1\nScore B: 5'
                ids=ui.enc(output)+[151645]
                logits=torch.zeros(len(ids),152064,dtype=torch.bfloat16)
                for ii,t in enumerate(ids):logits[ii,t]=20.
                data=serialize({'logits':logits})
                path=d/(k+'.safetensors');put(path,data,True)
                records[k]=dict(ids=ids,logits_sha256=sha(data),layout=v['sha'],physical=len(v['ids']),seed=v['seed'],
                    outside_left_pad=0,temperature=0,attended=sum(v['mask']),stop='EOS',ref_digest=v['ref_digest'],
                    rope='absolute_physical_zero_based',dtype='torch.bfloat16',cap=job['cap'])
            write(d/'receipt.json',dict(stage=stem,batch=gid,uuid=UIDS[0],rank=0,lease='cpu',adapter=stem in (T,V,U),
                    n=len(records),input=job['sha'],rows=records))
        assert cache3.seal(stem)
        out,total=audit_sampling.replay(stem,lambda k,x,y,m:audit_io.incremental(ui,stem,k,x,y,m))
        if stem==U:
            assert len(out)==4 and all(z['valid']and len(z['scores'])==2 for z in out.values())
            uv=[[x['u3'] for x in z['scores']]for z in out.values()]
            assert all(abs(layout.pair(*uv[j:j+2])['gap'])>3 for j in (0,2))
        if stem==V:assert out['c']['valid']
        if stem==T:assert out['q']['route']=='Reference'
        scores[stem]=total
    assert not audit_io.readout(ui,ui.enc('Score A: 5'),None)['valid']
    return scores
def numeric():
    # Exercise the scalar functions, never update any parameters.
    for d in (-6,-2,-1,0,1,2,6):
        r=joint.rho(torch.tensor(d,dtype=torch.float64))
        assert float(r)==(d*d if abs(d)<=2 else 4*abs(d)-4)
    for p in (True,False):
        for y in (0,1):
            for a,b in ((1.,2.),(2.,-2.),(-4.,0.),(1.,1.)):
                v=torch.tensor([[a,0],[b,0]],dtype=torch.float64)
                l,t=joint.pair_terms(v,y,p)
                s=(a+b)**2 if abs(a+b)<=2 else abs(a+b)*4-4
                assert abs(float(t[-1])-s/64)<1e-10
                assert torch.allclose(l,joint.pair_terms(v.flip(0),1-y,p)[0])
    assert tuple(fit_plan.NOMINAL)==tuple(round(t*100)for t in joint.WEIGHTS)
    assert [joint.KEYS[i]for i in (2,4,5,6)]==['q_obj_kl','focus_kl','compare_kl','dialogue_kl']
    return {'rho_tests':7,'physical_order':16,'shares':joint.WEIGHTS}
def scientific():
    assert all(gates.g1(40,86,1,15,7).values())
    assert all(gates.g2(41,40,22,40,64,64).values())
    for args in ((39,96,0,16,8),(44,85,0,15,8),(44,88,2,15,8),(48,96,0,14,8),(48,94,0,16,6)):assert not all(gates.g1(*args).values())
    for args in ((40,39,24,40,80,80),(42,40,22,40,81,81),(40,40,21,40,60,60),(40,40,24,39,64,64),(40,40,24,40,83,82),(40,40,24,40,0,0)):assert not all(gates.g2(*args).values())
    y={'valid':94,'wrong_marker':0,'mean_abs_delta':2.,'mean_abs_bias':0.,'correct':32}
    x={**y,'mean_abs_delta':1.5,'mean_abs_bias':.05,'correct':31}
    assert all(gates.human_limits(x,y).values())
    for key,v in [('valid',93),('correct',30),('mean_abs_delta',1.49999),('mean_abs_bias',.05001),('wrong_marker',1)]:
        assert not all(gates.human_limits({**x,key:v},y).values())
    assert gates.wrong_marker('Response A: 4')and not gates.wrong_marker('Response A: detail')
    assert gates.leakage("Verdict: A is match") and not gates.leakage("A gives a concrete example.")
    ui=jobs.interface()
    w,h,p,y=jobs.corpus()
    notes={k:layout.key_note(ui,r['gold'])for k,r in w.items()}
    assert gates.q_report(notes)['both']==48
    for k,r in w.items():
        assert truth.parse(r['question'])['value']==r['gold']
        assert [truth.claim(r['question'],v)[1] for v in r['candidates']]==r['claims']
    f=layout.note(ui,ui.enc('Focus: Clarity.')+[151645])
    notes.update({k:f for k in [*h,*y]})
    assert not jobs.extract_map(notes,False)
    assert len(jobs.extract_map(notes,True))==96
    cache={k:layout.take_claim(ui,ui.enc('Listed: direct\nClaim: 8')+[151645])for k in jobs.extract_map(notes,True)}
    for post,n,tbl in [(False,128,{}),(True,320,cache)]:
        groups=jobs.reviews(ui,notes,tbl,post)
        assert sum(len(z)for z in jobs.batches(U if post else B,groups))==n
    return dict(held_truth_and_claims=96,pre_C_empty=True,pre_B=128,post_B=320,threshold_cases=13)
def guard_check():
    data=[dict(pids=[],uuid=u,used=0)for u in UIDS];g=guard.handoff_valid
    rc=dict(passed=True);ab=dict(selected=False,readable=True)
    assert g({1:True},rc,data,ab)
    assert not g({1:True,2:False},rc,data,ab)
    assert not g({1:True},rc,data,{**ab,'selected':True})
    assert not g({1:True},{'passed':False},data,ab)
    for i in [0,1]:
        for key,value in [('used',100*2**20),('uuid','foreign'),('pids',[123])]:
            dummy=[x.copy()for x in data];dummy[i][key]=value
            assert not g({1:True},rc,dummy,ab)
    assert not g({},rc,data,ab)
    return 11
def plan_check():
    h,p,d=fit_plan.population()
    near=read(COLD/'near-kept.json')
    witnesses=read(HROOT/'monitor.json')
    reports=[]
    for count in (500,624):
        q=dict(sorted(p.items())[:count])
        blocks,monitor=fit_plan.assign(h,p,near,q,d)
        assert monitor==witnesses
        reports.append(fit_plan.verify_schedule(blocks,h,p,near,q,d))
    pool=read(HROOT/'reserves.json')
    selected=reserve.choose(h,h,pool,set())
    assert len(selected)==len(pool)==len(set(selected.values()))==65
    assert all(bucket(h[k])==bucket(pool[v])for k,v in selected.items())
    assert not reserve.choose(h,h,pool,set(pool))
    return dict(checked=reports,reserves=len(selected))
def main():
    hidden_cpu()
    files=list(HERE_F.glob('*.py'))+list(HERE.glob('*.py'))
    for f in files:ast.parse(f.read_text())
    paths=operation.dirs()
    a=dict(guard=guard_check(),numeric=numeric(),D5=scientific(),Fit=plan_check(),parents=paths)
    with tempfile.TemporaryDirectory(dir=CHECK)as temp, ExitStack()as stack:
        for obj in [cache3,audit_sampling]:stack.enter_context(patch.object(obj,'RUN',Path(temp)))
        a['fixture']=io_check()
    a['cpu_only']=True
    write(CHECK/'contract.json',a)
    print('passed',a['D5'],'schedule',len(a['Fit']['checked']),'parents',len(paths),list(a['fixture']))
if __name__=='__main__':main()
