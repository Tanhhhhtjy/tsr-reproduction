"""CPU-only binding, template, negative-control and drift-readout preflight; no model/load or fabricated results."""
from pathlib import Path
import sys, itertools
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
sys.path.append(str(FIT/'v4r/src'))
import fit_common as f, strata, jobs, truth, templates,layout, coordinates, joint, natural_cache, panel_math, torch
def check():
    clear_devices()
    assert not torch.cuda.is_initialized()
    p=verify_pin()
    v=f.V4
    spec=read(v/'protocol.json')
    assert hashfile(SPEC)==spec['spec']==p['spec']
    assert read(v/'freeze.json')['protocol']==hashfile(v/'protocol.json')
    assert pin()==spec['d4']and spec['runtime']==f.fit_code()
    for k,x in spec['inputs'].items():assert hashfile(v/k)==x
    pre=read(D/'checks/first.json')
    assert pre['manifest']==hashfile(stage_dir(Q)/'manifest.json')
    assert read(D/'signals/blind.json')['protocol']==pin()
    witness=read(D/'PERMANENT_EXCLUSIONS.json')
    train=read(v/'private/people.json');hold=read(v/'private/reserves.json')
    eligible,_=strata.frame();assert {**hold,**train}==eligible and not set(hold)&set(train)
    counts=strata.validate(train);avail=Counter(map(f.bucket,hold.values()))
    assert min(avail[k]for k in counts if k[0]=='HS2')>=2
    w,h,a,s=jobs.corpus()
    assert set(x['source']for x in w.values()).isdisjoint(x['source']for x in a.values())
    ui=jobs.interface()
    np=0
    for key,z in a.items():
        teacher=templates.program_template(ui,key,z)
        for r in teacher['orders']:
            verdict=ui.decode(r['body'])
            assert verdict.startswith('Verdict: A is ')and verdict.endswith('.\n')and 'Score' not in verdict
        inputs,xy,labels,splits,win=joint.digit_pack(teacher,'cpu',[15,20])
        assert labels.tolist()==sum([r['body']for r in teacher['orders']],[])
        assert tuple(map(len,[r['body']for r in teacher['orders']]))==splits
        assert xy.size(1)==4+labels.numel()and win==z['winner']
        for c in teacher['extract']:
            x,start,t=joint.seq_pack(c,'cpu')
            assert start==len(c['ids'])-1 and t.tolist()==c['target'] and t[-1].item() in END
        np+=1
    # Artificial marker fixture verifies indexing, not a model result or a preference record.
    open_sketch='One example is specific.\nScore A: 4\nScore B: 3'
    mark=ui.enc(open_sketch)+[151645]
    focus=layout.note(ui,ui.enc('Focus: Clarity.')+[151645])
    q=jobs.load_inputs(Q)
    pairs=0
    for k,r in s.items():
        req=jobs.paired(ui,k,'human',B,r['question'],r['candidates'],focus)
        body,reason=templates.make_human(ui,k,r,q[jobs.qid(k)],[x for _,x in req],focus['ids']+[151645],focus,[{'ids':mark}]*2)
        assert reason=='ok'
        data,xy,labels,splits,y=joint.digit_pack(body,'cpu')
        assert not splits and not labels.numel() and xy.shape==(2,4)
        for i,(_,item)in enumerate(req):
            assert natural_cache.one(ui,item,dict(ids=mark))[0]==body['orders'][i]
        pairs+=1
    for pre,post,ok in [(48,50,False),(49,52,True),(50,51,False),(50,52,True),(53,52,False),(54,54,True)]:
        assert panel_math.post(4,4,post-pre,0,2,-3,pre)==ok
    assert not torch.cuda.is_initialized()
    return dict(kind='pure CPU, only test fixtures, no model outputs',binding=True,d4=pin(),fit=hashfile(v/'protocol.json'),
        quota=len(train),unused=len(hold),q_bound=len(q),hard_source_held=len(w)//2,verdict_C_coordinate_views=np,
        comparison_index_pairs=pairs,drift_cases=6,prior_exclusions=hashfile(D/'PERMANENT_EXCLUSIONS.json'),evaluations_read=0)
if __name__=='__main__':
    x=check()
    write(D/'analysis/preflight.json',x)
    print(compact(x))
