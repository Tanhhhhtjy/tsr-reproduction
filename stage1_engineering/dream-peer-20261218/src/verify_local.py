"""CPU cross-check of NEW calculations for the eligible panel. No model, no evaluation worker."""
import json,hashlib,math,sys,statistics
from pathlib import Path
from collections import Counter
from fractions import Fraction
import numpy as np
import scipy.stats as st
R=Path(__file__).resolve().parents[1];D=R.parent/'dream-history-read-20261216'
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
load=lambda x:json.loads(x.read_bytes())
def read(k):return load(R/'checks'/(k+'.json'))
def verify():
    # Reconstruct eligibility and alternate independently from the old top-answer labels.
    base={r['q']:r for r in read('joined') if r['arm']=='old_h'}
    labels=read('contrast');allowed=read('feasibility')
    pm=load(D/'inputs/mapping.json')
    assert len(base)==140 and len(pm)==len(base)
    selected={}
    for q,r in base.items():
        if r['k']<3 or r['top'][0]['grade']=='U':continue
        head,*rest=r['top']
        if pm[r['root']]['early_match']:continue
        rest=[z for z in rest if z['grade'] in ('N','Y')]
        assert rest
        diff=[z for z in rest if z['grade']!=head['grade']]
        key=lambda z:hashlib.sha256(('dream-peer-contrast|20261218|'+q+'|'+z['hash']).encode()).digest()
        alt=sorted(diff or rest,key=key)[0]
        selected[q]=(head['hash'],alt['hash'],head['grade']+alt['grade'])
    assert selected=={v['q']:(v['prior'],v['rival'],v['type']) for v in allowed['manifest'] if not (v['training_overlap'] or v['compared_prior'])}
    expected=Counter(v[2] for v in selected.values());assert expected=={'NY':28,'YN':28,'NN':53,'YY':15}
    assert {q:v[2] for q,v in selected.items() if v[2][0]!=v[2][1]}=={r['q']:r['group'] for r in labels['records']}
    assert all(Counter(r['relation'] for r in labels['records'] if r['group']==k or k=='all')==labels['results'][k]['relations'] for k in ['NY','YN','all'])
    assert st.binom.sf(34,56,.5)<=.05<st.binom.sf(33,56,.5)
    for prob,val in allowed['results']['clean']['power'].items():assert abs(st.binom.sf(34,56,float(prob))-val)<1e-12
    # Bind only the 43 already scored question files to focus coordinates. Validate all 86 sliding scans
    # by prefix differences. Do not import contrast, location or score implementation.
    anchors={v['q']:v for v in read('local-bound')['events']}
    targets={v['q'] for v in labels['records'] if v['negative']=='FF'}
    calc=read('local');assert targets==set(anchors)==set(v['q'] for v in calc['events']) and len(targets)==43
    qdata=load(D/'inputs/layouts.json')
    hits=[];changes=Counter();votes=Counter();cases=0
    for v in calc['events']:
        q=v['q'];pos=anchors[q];i=base[q]['root'];assert pos['root']==i
        slot=selected[q]
        assert pos['N']['answer']==slot[slot[2].index('N')] and pos['Y']['answer']==slot[slot[2].index('Y')]
        with np.load(D/'raw/M1'/(i+'.npz'),allow_pickle=False) as npz:
            log=np.asarray(npz['log'],dtype=np.float64)
        start=0;worst={}
        for a in qdata[i]['candidates']:
            count=len(a['suffix']);key=a['answer'];rows=log[start:start+count,:];start+=count
            if key not in (pos['N']['answer'],pos['Y']['answer']):continue
            g='N' if key==pos['N']['answer'] else 'Y'
            assert pos[g]['offset']==5 and a['suffix'][-3:]==[128001,198,128001]
            assert max(abs(rows[:,0]-rows[:,1]-rows[:,2]))<0.00001
            vals=-rows[5:-3,2];cases+=1
            N=len(vals);L=min(N,24)
            v0=[0.]
            for val in vals:v0.append(v0[-1]+float(val))
            sub=[(v0[k+L]-v0[k])/L for k in range(N+1-L)]
            worst[g]=max(sub);where=sub.index(max(sub))
            assert abs(v[g]['surprise']-worst[g])<1.e-10 and v[g]['start']==where
            if g=='N':
                point=pos['focus']['token']
                assert a['suffix'][5+point]==pos['focus']['tid']
                hits0=[j<=point<j+L for j in range(len(sub))]
                assert hits0[where]==v['locate']['hit'] and sum(hits0)==v['locate']['ways']
                hits.append((hits0[where],Fraction(sum(hits0),len(sub))))
        assert start==len(log)
        ok=worst['N']>worst['Y'] if worst['N']!=worst['Y'] else slot[2]=='YN'
        assert ok==v['ok_select'] and v['prior']==slot[2][0]
        changes[slot[2][0]+('Y' if ok else 'N')]+=1
        votes[slot[2][0]+'_'+('correct' if ok else 'wrong')+'_'+('hit' if v['locate']['hit'] else 'outside')]+=1
    assert cases==86 and changes=={'NN':11,'NY':11,'YY':13,'YN':8}
    tot=sum(v[0] for v in hits);null=sum(v[1] for v in hits)
    assert tot==10 and abs(float(null)-calc['stats']['located']['random'])<1e-10
    output=dict(technical='PASS',script=digest(Path(__file__)),checks='pair selection, counts, trial coordinates, token row scans and switch accounting only. Same analyst, no second annotation.',
             selected=expected,full_pairs=len(targets),scans=cases,point_hits=tot,uniform_exact=str(null),uniform=float(null),changes=changes,breakdown=votes)
    encoded=(json.dumps(output,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
    p=R/'checks/local-verification.json'
    if p.exists():assert p.read_bytes()==encoded
    else:
        with p.open('xb') as f:f.write(encoded)
    print(output)
if __name__=='__main__':verify()
