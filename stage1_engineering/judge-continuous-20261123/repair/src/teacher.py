import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from runtime import base,frozen,digest
from common import read_rows
from adapter import attach_soup
from distill import prefix,letters,read
from judgment import pair
import torch

def main():
    isolate('teacher');frozen()
    sh=load(OUT/'checks/shared.json')
    for k,h in sh['teacher_files'].items():pin(TEACHER/k,h)
    model,tok=base();model=attach_soup(model,TEACHER)
    assert not any(p.requires_grad for p in model.parameters())
    ab=letters(tok);rows=read_rows();schedule=load(B/'schedule.json')
    order=schedule['train_pair_order'];meta={r['row']:r for r in load(B/'index.json')}
    receipts={};lineage=dict(adapter=sh['teacher_files'],schedule=sha(B/'schedule.json'),
                            code=sha(SRC/'distill.py'),teacher=sha(Path(__file__)),serving=sha(SRC/'adapter.py'))
    with torch.inference_mode():
        for block in range(1277):
            p=OUT/'teacher-cache'/f'{block+1:04d}.json';ids=order[block*4:(block+1)*4]
            if not p.exists():
                views=[]
                for i in ids:
                    assert meta[i]['role']=='judge' and meta[i]['split']=='train'
                    for flip in (False,True):
                        pref=prefix(tok,rows[i],flip)
                        assert len(pref)+2==meta[i]['lengths'][int(flip)]<=4096
                        # A provisional last token leaves its causal prefix unchanged.
                        letter=ab[0]
                        v,e,z=read(model,pref,letter,ab,tok.eos_token_id)
                        if z[1]>z[0]:
                            letter=ab[1];v,e,new_z=read(model,pref,letter,ab,tok.eos_token_id)
                            assert torch.equal(z,new_z)
                        assert torch.isfinite(v).all() and torch.isfinite(e).all()
                        assert max(abs(v.exp().sum().item()-1),abs(e.exp().sum().item()-1))<1e-12
                        views.append(dict(row=i,flip=flip,prefix_sha256=digest(pref),input_tokens=len(pref)+1,
                            letter_id=letter,ab_logits=z.tolist(),verdict_logp=v.tolist(),eos_logp=e.tolist()))
                put(p,dict(block=block+1,views=views,lineage=lineage))
            doc=load(p)
            assert doc['lineage']==lineage and doc['block']==block+1
            assert [(x['row'],x['flip']) for x in doc['views']]==[(i,f) for i in ids for f in (False,True)]
            receipts[p.name]=sha(p)
            if (block+1)%8==0 or block==1276:progress_step(arm_dir(ARM),block+1,1277,phase='teacher-cache')
        old=load(PH3/'runs/PL/development.json');evidence=[];max_diff=0
        for j,i in enumerate(schedule['validation_direct'],1):
            p=PH3/'runs/PL/public'/f'{i}.json';pin(p,old['readout_hashes'][str(i)])
            ref=load(p);now=pair(model,tok,rows[i])
            for a,b in zip(now['orders'],ref['orders']):
                assert (a['flip'],a['prefix_sha256'])==(b['flip'],b['prefix_sha256'])
                d=a['a']-a['b'];r=b['a']-b['b']
                assert (d>0)-(d<0)==(r>0)-(r<0),(i,a['flip'])
                max_diff=max(max_diff,abs(a['a']-b['a']),abs(a['b']-b['b']))
            evidence.append(dict(row=i,original=sha(p),orders=now['orders']))
            if j%10==0:progress_step(arm_dir(ARM),j,290,phase='teacher-public-reproduction')
    put(OUT/'checks/teacher-public.json',dict(directions=2*len(evidence),all_directions_same=True,max_abs_AB_logit=max_diff,raw=evidence))
    put(OUT/'checks/teacher.json',dict(verified=True,pairs=5108,directions=10216,blocks=receipts,lineage=lineage,
        history_sha256=sha(OUT/'checks/teacher-public.json'),public_directions=2*len(evidence),peak_GiB=torch.cuda.max_memory_allocated()/2**30))
if __name__=='__main__':main()
