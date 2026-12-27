"""Seal the training-time signal first. No judgments, votes or post-update probabilities."""
from pathlib import Path
import sys,math,io,collections
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
U='pair-shift';V='history-read';header=[27,91,78191,91,397];eos=[128001,198,128001]
def model(k):
    rawmeta=source(k,'raw/M1.json')
    assert rawmeta['arm']=='M1'
    assert rawmeta['protocol']==sha(raw(k,'protocol.json'))
    return source(k,'inputs/mapping.json'),source(k,'inputs/layouts.json'),{q['id']:q for q in rawmeta['rows']}
def vector(k,i,layout,entry,keep):
    b=raw(k,f'raw/M1/{i}.npz');assert sha(b)==entry['archive']
    with np.load(io.BytesIO(b),allow_pickle=False)as npz: lp=npz['log'].astype(np.float64)
    assert lp.shape==(entry['scored'],4) and np.isfinite(lp).all() and lp[:,2].max()<=0
    assert abs(lp[:,0]-lp[:,1]-lp[:,2]).max()<5e-5
    ret={};ids={};j=0
    for z,c in zip(layout['candidates'],entry['answers'],strict=True):
        tok=z['suffix'];n=len(tok);key=z['answer'];part=lp[j:j+n,2];j+=n
        assert n==c['n'] and key==c['answer'] and abs(math.fsum(part)-c['logp'])<1e-9
        if key not in keep:continue
        assert key not in ret and tok[:5]==header and tok[-3:]==eos and n>8 and 128001 not in tok[5:-3]
        a=math.fsum(part[5:-2]);u=math.fsum(part[5:-3])
        ret[key]=dict(n=n-7,live=a/(n-7),body=u/(n-8),stop=float(part[-3]),chars=z['L'],answer=key)
        ids[key]=tok
    assert set(ret)==set(keep) and j==entry['scored']
    return ret,ids
def main():
    um,ul,ur=model(U);vm,vl,vr=model(V)
    safe=set(source('disagreement','checks/safe.json')['allow'])
    withdrawn=set(source('supply','checks/withdrawn.json'))|set(source('opportunity','checks/withdrawn.json'))
    assert len(um)==139 and set(um)==set(ul)==set(ur) and set(um)<=set(vm)&(safe-withdrawn)
    assert len({u['q']for u in um.values()})==len(um)
    assert len({u['raw_index_zero_based'] for u in um.values()})==139
    out=[]
    for i in sorted(um,key=int):
        x,y=um[i],vm[i];H=x['H'];R0=x['R'];B=y['selectedB']
        assert y['selectedH']==H and len({H,R0,B})==3
        assert x['q']==y['prompt'] and ul[i]['prefix']==vl[i]['prefix'] and not x['answer_cut']
        assert x['prompt_cut']==y['cut'] and x['early']==y['early_match']
        assert [t['answer']for t in ur[i]['answers']]==[H,R0]
        pair,s=vector(U,i,ul[i],ur[i],{H,R0});alt,t=vector(V,i,vl[i],vr[i],{H,B})
        assert s[H]==t[H]
        h,r,b,h2=pair[H],pair[R0],alt[B],alt[H]
        assert h['chars']==x['H_length'] and r['chars']==x['R_length']
        assert h['n']+7==x['Hn'] and r['n']+7==x['Rn']
        d=r['live']-h['live'];body=r['body']-h['body'];repeat=r['live']-h2['live'];late=r['live']-b['live']
        out.append(dict(i=int(i),q=x['q'],row=x['raw_index_zero_based'],H=h,R=r,H_check=h2,B_later=b,
                        cut=x['prompt_cut'],early=bool(x['early']),clean=not(x['prompt_cut']or x['early'])and r['chars']<=2500,
                        sign=d,alert=d>0,body=body,repeat=repeat,after_B_only=late))
    assert len(out)==139
    h=put('signals.json',out)
    rec=dict(signals=h,code=code('signals.py'),decision=PIN,manifests=MAN,pins=inputs,
         ids=len(out),unique_questions=len({x['q']for x in out}),updated_model_inputs=0,votes_read=0,
         model='M1',primary='D1 H,R same batch',other_batch='H repeat and later B, both read with M1, diagnostic only',
         original_units=sum(r['H']['n']+r['R']['n']for r in out))
    print('sealed',put('sealed.json',rec),'rows',len(out),'inputs',len(inputs),'signals',h)
if __name__=='__main__': main()
