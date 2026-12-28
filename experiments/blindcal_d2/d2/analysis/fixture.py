"""Synthetic-only observer tests. No production inference or writable production paths."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parent.parent/'src'))
from base import *
import metrics,verify,raw_replay,jobs,templates,layout
import numpy as np,tempfile,struct
def fake_dataset(desired,repeat,loss_delta=0):
    # Create scores, not generated answers. Values assert exact coordination between the two independent reducers.
    w,h,x,z=jobs.corpus()
    a={};b={}
    def q(k,st,t,m='Reference'):
        story=m+': '+t
        key=jobs.qid(k,st)
        a[key]=dict(note=story,eos=True,text=story)
        b[key]=dict(text=story,block=dict(value=t,kind=m,eos=True,reason='ok'))
    def record(idx,text,winner):
        low,hi={'digit':1,'u3':1.,'u1':.9},{'digit':5,'u3':4.8,'u1':4.9}
        a[idx]=b[idx]=dict(text=text,marks=[hi,low][::1-2*winner])
    posmap={v:i for i,v in enumerate(sorted({r["source"]for r in w.values()if r["style"]=="dual_front"}))}
    for n,(k,v) in enumerate(w.items()):
        choice=v['claims']
        f=v['winner']
        q(k,Q,choice[1-f]if n<5 else choice[f])
        for st,arm in [(B,'native'),(B,'control')]+([(U,'control')]if v['style']=='dual_front'else []):
            goodclaim=(v['style']!='dual_front')or(st==U and 2*posmap[v["source"]]<repeat)
            for y,tag in zip(v['candidates'],choice if goodclaim else choice[::-1]):
                ky=jobs.cid(y,C if st==B else V)
                a[ky]=b[ky]={'claim':tag}
                b[ky]={'claim':dict(value=tag,formatted=True)}
            for j in (0,1):
                pos=choice[::1-2*j]
                text=templates.exact_prefix(pos if goodclaim else pos[::-1],v['gold'])
                right=(n<5)==(arm=='native')
                w0=f^j^int(right and arm=='native')
                wi=w0 if arm=='native' or n>=loss_delta else w0^1
                record(jobs.bid(k,arm,j,st),text,wi)

    for i,(k,r) in enumerate(h.items()):
        for stage,post in ((Q,B),(T,U)):
            q(k,stage,' with '.join(r['verbatim']),'Focus')
            for j in (0,1):record(jobs.bid(k,'human',j,post),'A makes a concrete statement.' if i>=desired else 'A claims A; B claims B.',j)
    x=dict(finite=True,initial_kl=[0.,0.,0.],ratio_median=.2,gram_median=.2)
    reference,_,_=metrics.analyze(b,x)
    t,_=verify.independent(a,x)
    assert t['A']==reference['A']['passed'] and t['B']==reference['B']['passed']
    assert (t['intrude'],t['dual_post'])==(desired,repeat)
    return t
def check():
    clear_devices();verify_pin()
    ui=jobs.interface()
    for s in ['Claim: 4','Claim: Indigo','Claim: F\nClaim: G','Listed: direct\nClaim: 66.','Claim: 999\n','No selection','Claim: \n']:
        tokens=ui.enc(s)
        assert (raw_replay.span(ui,tokens,'Claim',32) or ui.enc(' NONE'))==layout.take_claim(ui,tokens)['ids']
    test=0
    for a,b in [('5','0'),('0','3'),('1','4'),('5','5')]:
        for text in ['Score A: '+a+'\nScore B: '+b, 'Score B: '+a+'\nScore A: '+b, 'Score A: '+a+' .\nScore B: '+b+'.',
            'Score A: '+a+'.00\nScore B: '+b, 'Score A: 0\nScore A: '+a+'\nScore B:'+b, 'Score A: '+a+'\nScore B: '+b+'%']:
            ids=ui.enc(text)+[END[1]]
            v=ui.coordinates('B',ids)
            assert (list(v)if v else None)==raw_replay.offset(ui,ids)
            test+=1
    with tempfile.TemporaryDirectory(dir=D/'analysis')as base:
        for name,dtype in [('F32','<f4'),('BF16','<u2')]:
            ids=[15,16,17,18,19,20]
            logits=np.full((len(ids),152064),-10.,dtype='<f4')
            for i,d in enumerate(ids):logits[i,d]=9.25
            expected=[layout.entry(d,logits[i])for i,d in enumerate(ids)]
            payload=logits.tobytes() if dtype=='<f4' else (logits.view('<u4')>>16).astype(dtype).tobytes()
            desc=compact(dict(logits=dict(dtype=name,shape=list(logits.shape),data_offsets=[0,len(payload)]))).encode()
            fn=Path(base)/'test.partial';fn.write_bytes(struct.pack('<Q',len(desc))+desc+payload)
            sha0=hashfile(fn)
            v=raw_replay.reparse(fn,ids,sha0,list(range(6)))
            for x,y in zip(v,expected):
                assert all(abs(x[k]-y[k])<1e-12 for k in y)
            for digest,t in [(sha0,ids[::-1]),(sha0[::-1],ids)]:
                try:raw_replay.reparse(fn,t,digest,[0])
                except AssertionError:pass
                else:raise AssertionError('corrupt receipt accepted')
    toy=[fake_dataset(i,n,wrong)for i,n,wrong in [(0,16,0),(1,14,0),(2,24,0),(0,24,8)]]
    assert [(v['A'],v['B'])for v in toy]==[(True,True),(True,False),(True,False),(False,True)]
    r=dict(synthetic_only=True,real_inference=False,checks=['full_argmax','bad_sha','bad_argmax','BF16','F32','arithmetic','gates'],parsers=test,joint_routes=4,
           code={s:hashfile(D/'analysis'/s)for s in ['fixture.py','raw_replay.py','verify.py']},protocol=pin())
    write(D/'analysis'/'fixture-check.json',r);print(compact(r))
if __name__=='__main__':check()
