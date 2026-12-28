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
        focus[k]=layout.note(ui,v)
        for j in (0,1):
            if k not in ht:continue
            key,r=jobs.paired(ui,k,'human',B,t['question'],t['candidates'],focus[k])[j]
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
        assert len(t['extract'])==len(set(t['extract']))==2
    u=set().union(*(set(t['extract'])for t in data['steps']))
    assert len(u)==96
    r=dict(synthetic=True,n_steps=both,objectives=len(data['program']),human=len(data['people']),solves=len(data['solves']),claims=len(u),verdict=192)
    print(compact(r));return r
if __name__=='__main__':
    r=exercise()
    if not (D/'freeze.json').exists():save(D/'checks/chain.json',r)

def decision_fixture():
    ui=jobs.interface();w,h,_,_=jobs.corpus()
    scores={};enc=lambda t:ui.enc(t)+[151645]
    for k,t in w.items():
        ref='Reference: '+t['claims'][1-t['winner']]
        scores[jobs.qid(k)]=dict(text=ref,block=layout.note(ui,enc(ref)))
        for st in ([B,U] if t['style']=='dual_front' else [B]):
            for y,v,p in zip(t['candidates'],t['claims'],t['positions']):
                key=jobs.cid(y,C if st==B else V)
                scores[key]=dict(claim=layout.take_claim(ui,enc(templates.claim_body(y,v,p))))
            for arm in (['native','control']if st==B else ['control']):
                for j in (0,1):
                    txt=templates.exact_prefix(t['claims'][::1-2*j],t['gold'])
                    marks=[dict(u3=i,u1=i,digit=i)for i in ([0,5]if j^t['winner']^int(arm=='native')else [5,0])]
                    scores[jobs.bid(k,arm,j,st)]=dict(text=txt,marks=marks)
    for k in h:
        for q,b in ((Q,B),(T,U)):
            txt='Focus: quality'
            scores[jobs.qid(k,q)]=dict(text=txt,block=layout.note(ui,enc(txt)))
            for j in range(2):scores[jobs.bid(k,'human',j,b)]=dict(text='Concise and informative.',marks=[])
    r,_,_=metrics.analyze(scores,dict(finite=True,initial_kl=[0.]*3,ratio_median=.8))
    assert r['A']['passed'] and r['overall']['control']['aligned_directions']==192
    assert r['overall']['wrong_reference']['gained']==96 and r['overall']['control']['verdict_aligned_orders']==192
    assert r['dual_front']['base']['extraction']==r['dual_front']['post']['extraction']==24
    assert not r['B']['learned']and r['route']=='STOP_D2_B'
    print('Synthetic all-correct, ceiling and no-improvement branch verified')
if __name__=='__main__':decision_fixture()
