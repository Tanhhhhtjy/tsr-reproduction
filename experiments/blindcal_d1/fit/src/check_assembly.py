"""Dry wire with in-memory fabricated CPU tapes; never writes an optimizer input or a sampled row."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import torch,random,numpy as np
import assembly,fit_plan,layout,neighbors,verify_work,tests,native_sampling,truth,coordinates,jobs
def uniform_test(q):
    d=torch.device('cpu')
    rows=list(q.items())[:8]
    values=native_sampling.draws(rows,24,d)
    rev=native_sampling.draws(rows[::-1],24,d)
    assert torch.equal(values,torch.flip(rev,[1]))
    assert torch.equal(values[:,4],native_sampling.draws([rows[4]],24,d)[:,0])
    tables=native_sampling.make_table(d)
    gens=[random.Random(v['seed']) for _,v in rows]
    rng=np.random.default_rng(20261228)
    for i in range(24):
        z=rng.normal(0.,[.1,1.,16.,70.][i%4],(8,152064)).astype('f4')
        out=native_sampling.choose(torch.from_numpy(z),values[i],tables)
        for j,y in enumerate(out.flatten().tolist()):
            u=gens[j].random();assert u==values[i,j]
            s=np.exp(z[j].astype('f8')-max(z[j])).cumsum()
            assert y==s.searchsorted(u*s[-1],side='right')
    return 8*24
def mk(ui,t,txt,limit):
    ids=ui.enc(txt)+[END[-1]]
    assert len(ids)<=limit
    return dict(ids=ids,seed=t['seed'],stop='EOS',ref_digest=t['ref_digest'],layout=t['sha'],
        cap=limit,temperature=float(t['seed'] is not None))
def test():
    hidden_cpu()
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    ui=jobs.interface()
    h,p,a=fit_plan.population()
    q=assembly.first(ui,h,p)
    # An independently sealed, input-only layout digest. The fixtures below never leave RAM.
    pin=assembly.name_manifest(q)
    raw={}
    for k in h:
        key=assembly.qcall(k)
        raw[key]=mk(ui,q[key],'Focus: Answer the actual request and preserve its constraints.',256)
    for k,r in p.items():
        key=assembly.qcall(k)
        t=truth.parse(r['question'])
        correct=tests.example(t)
        if r['variant']==1:correct='Work: 2+2=7\nReference: '+r['gold']
        raw[key]=mk(ui,q[key],correct,256)
    assembly.require_batch(raw,q,256)
    sig=next(iter(q))
    val=raw[sig]['layout']
    raw[sig]['layout']='invalid'
    try:assembly.require_batch(raw,q,256)
    except AssertionError:pass
    else:raise AssertionError('bad digest passed')
    raw[sig]['layout']=val
    z,idx=neighbors.sampler_inputs(ui,p)
    rng=uniform_test(z)
    # Each case tests the rule that raw first-digit context may differ from truth,
    # whereas the teacher text is always generated from independently derived claims.
    near={}
    for k,c in idx.items():
        t=truth.parse(p[k]['question']);pos=t['value']
        alt=next((v for v in p[k]['claims'] if v!=pos),None)
        assert alt
        for i,n in enumerate(c):
            ans=pos if i in (0,2)else alt
            near[n]=mk(ui,z[n],ans,24)
    assembly.require_batch(near,z,24,True)
    rows,_=assembly.second(ui,h,raw);assert len(rows)==3072
    comparisons={k:mk(ui,t,'A gives more detail. B gives a shorter answer.\nScore A: 2\nScore B: 4',224)for k,t in rows.items()}
    # Negatives: missing header, template intrusion and extra lines may never be admitted.
    e=next(iter(rows));r=rows[e]
    import templates,natural_cache,ast,native
    # Replay the pinned legacy parser on synthetic raw rows without importing its filesystem globals.
    rt=PC/'src/runtime.py'
    assert hashfile(rt)=='2bb7f534cdc97206e96568a64e4deded3d1beb02a2aad940daff14db699ca3f5'
    functions=[t for t in ast.parse(rt.read_bytes()).body if isinstance(t,ast.FunctionDef)and t.name=='parse']
    env=dict(hard=ensure,pp=native)
    exec(compile(ast.Module(body=functions,type_ignores=[]),str(rt),'exec'),env)
    cases=0
    for gap in [' ', '\n','\n\n','  ', '\t']:
        for d in range(6):
            rep=mk(ui,r,'B adds two concrete examples.'+gap+f'Score A: {d}\nScore B: {5-d}',224)
            tape,why=natural_cache.one(ui,r,rep);old=env['parse'](rep['ids'],'EOS')
            assert why=='ok'and [tape['length'],tape['coords']]==[old['body'],old['at']]
            assert tape['suffix']==rep['ids'][:old['at'][1]]
            assert ui.decode(tape['suffix'][:tape['length']]).strip()=='B adds two concrete examples.'
            cases+=1
    assert cases==30
    comparisons[e]=mk(ui,r,'B adds two examples. Score A: 2 Score B: 4',224)
    for val in ['No two scores here.','A claims 3; B claims 4.\nScore A: 3\nScore B: 5',
                'One.\nTwo.\nThree.\nFour.\nScore A: 5\nScore B: 4']:
        assert natural_cache.one(ui,r,mk(ui,r,val,224))[0] is None
    pack,stats,side=assembly.label_join(ui,h,p,a,raw,comparisons,near)
    assert stats['verified']==288 and stats['first_failed_but_program_supervised']==288
    assert len(pack['people'])==1536 and len(pack['steps'])==384
    assert set(p)<=pack['program'].keys() and 612<=len(pack['program'])<=648
    assert all(h[k]['winner']==row['winner']for k,row in pack['people'].items())
    assert all(row['winner']==p[k]['winner']for k,row in pack['program'].items()if k in p)
    assert all(pack['people'][k]['orders'][0]['suffix'][-1]!=19 for k in h)
    assert sum(r['style'].startswith('dual_')for r in pack['program'].values())==288
    assert len(pack['solves'])==len(side['work_candidates'])//2
    assert not torch.cuda.is_initialized()
    for k in [next(iter(h)),next(iter(p))]:
        q0=q[assembly.qcall(k)]
        z=h[k]if k in h else p[k]
        v=ui.question(z['question']);assert v[0]==q0['ids'] and not q0['slots']
    result=dict(historical_parser=hashfile(rt),prefix_checks=cases,fixture_only=True,generated_sequences=0,optimizer_steps=0,raw_model_loaded=False,fit_lease_allowed=False,
        q_rows=len(q),label_free_q_layout_hash=pin,open_directions=len(rows),seeded_inverse_cdf_checks=rng,
        forced_bad_first_work=288,retained_bad_first_program=288,full_program=576,human_bt=1536,
        fixture_steps=len(pack['steps']),actual_program_coverage_pending=True,
        fixture_near_count=len(pack['program'])-576,observed_neighbor_pairs=None,
        versions={t.name:hashfile(t)for t in (Path(__file__),HERE_F/'native_sampling.py',HERE_F/'assembly.py',HERE_F/'natural_cache.py')})
    write(CHECK/'assembly-final.json',result)
    print(compact(result))
if __name__=='__main__':test()
