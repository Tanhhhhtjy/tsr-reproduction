"""CPU only, in-memory contracts, strictly synthetic notes. No scientific receipt is materialized."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import jobs,templates,layout,native,metrics,truth,tests
from unittest.mock import patch
def exercise():
    clear_devices()
    ui=jobs.interface();pi,hi,pt,ht=jobs.corpus()
    first={};focus={};typed={};comparisons={}
    for k,t in {**pt,**ht}.items():
        s=tests.example(truth.parse(t['question'])) if k in pt else 'Focus: Explain the core idea.'
        v=ui.enc(s)+[END[1]]
        first[jobs.qid(k)]={'row':{'ids':v}}
        focus[k]=layout.terminal(ui,v)
        for j in (0,1):
            if k not in ht:continue
            key,r=jobs.paired(ui,k,'human',B,t['question'],t['candidates'],focus[k]['ids'])[j]
            typed[key]=r
            out='A mentions the example.\nScore A: 3\nScore B: 4'
            comparisons[key]={'row':{'ids':ui.enc(out)+[END[1]]}}
    original=read;written={}
    def fixture(f):
        if f.name=='blind-index.json':return first
        if f.name=='pair-index.json':return comparisons
        return original(f)
    loads={Q:jobs.load_inputs(Q),B:typed}
    with patch.object(templates,'read',fixture),patch.object(templates,'hashfile',return_value='FIXTURE'),patch.object(templates,'pin',return_value='FIXTURE'),patch.object(templates,'write',side_effect=lambda p,t:written.update({p.name:t})),patch.object(jobs,'load_inputs',side_effect=loads.get):
        receipt=templates.micro(ui,focus)
    data=written['package.json']
    assert receipt['steps']==48 and receipt['program']==96
    assert len(data['solves'])==96 and len(data['people'])==48
    assert sorted(v for row in data['steps']for v in row['program'])==sorted(pt)
    assert not (set(pi)|set(hi))&set().union(*(set(data[k]) for k in ['solves','people','program','anchors']))
    both=0
    for t in data['steps']:
        a,b=(data['program'][k]for k in t['program'])
        assert a['source']==b['source']==t['source'] and a['winner']!=b['winner']
        both+=1
        assert len(t['solve'])==2 and set(t['solve'])<=set(pt)
        assert t['human']in ht
    # Metric reader: key obeyed, swaps never flip, both claims extracted. All are hand-labelled fixtures.
    d={}
    for k,t in pi.items():
        v=tests.example(truth.parse(t['question']));b=layout.terminal(ui,ui.enc(v)+[END[1]])
        d[jobs.qid(k)]=dict(text=v,block=b)
        for st,arm in [(B,'native'),(B,'control'),(U,'control')]:
            for j in (0,1):
                a=t['claims'][::1-2*j]
                text=templates.exact_prefix(a,t['gold'])
                marks=[dict(u1=k,u3=k,digit=k)for k in ([5,0] if a[0]==t['gold']else [0,5])]
                d[jobs.bid(k,arm,j,st)]=dict(text=text,marks=marks)
    for k,t in hi.items():
        s='Focus: '+', '.join(t['verbatim'])
        for st,step in [(B,Q),(U,T)]:
            d[jobs.qid(k,step)]=dict(text=s,block=layout.terminal(ui,ui.enc(s)+[END[1]]))
            for j in (0,1):d[jobs.bid(k,'human',j,st)]=dict(marks=None,text='Normal comparison.')
    res,views,mixed=metrics.analyze(d,dict(finite=True,initial_kl=[0.,0.,0.],ratio_median=1))
    assert len(views)==96 and len(mixed)==16
    assert res['regular']['control']['both']==24
    assert res['overall']['control']['aligned_correct']==96 and res['mixed']['base']['ok']==16
    assert not res['fit_scientifically_eligible'] and not res['A']['restore']and not res['B']['learned']
    aa=dict(fixture_only=True,n_steps=both,all_program_used=True,held_out_leakage=0,synthetic_claim_views=96,
            no_recovery_no_gate=True,model_inference=False,training=False)
    save(D/'checks/chain.json',aa)
    print(compact(aa))
if __name__=='__main__':exercise()
