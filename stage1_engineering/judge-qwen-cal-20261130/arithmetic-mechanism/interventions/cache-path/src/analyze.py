from pathlib import Path
from collections import defaultdict
import sys
import torch
import numpy as np
from safetensors.torch import load_file
K=Path(__file__).resolve().parents[1];sys.path.insert(0,str(K.parent/'src'));from common import *
torch.set_num_threads(1)
sp='c3a719a530f0a9350a70b1e315f01916053d2a9b0bc79435f4d1de2648396ae2'
assert sha(K/'protocol.json')==sp
def score(v):
    x=v.float().numpy().astype(np.float64);w=np.exp(x-x.max());allp=w/w.sum();p=allp[15:21];z=p.sum();p=p/z
    return dict(u=float(p@np.arange(6)),Z=float(z),digit_logit=x[15:21].tolist(),top=int(x.argmax()))
def decompose(u):
    uu,aa,au,ua=[u[v] for v in ('UU','AA','AU','UA')]
    g1,g2=au-uu,aa-ua;o1,o2=ua-uu,aa-au
    return dict(total=aa-uu,glyph_at_U=g1,glyph_at_A=g2,other_at_U=o1,other_at_A=o2,glyph_average=(g1+g2)/2,other_average=(o1+o2)/2,interaction=aa-ua-au+uu)
out={}
for mod in ('base','Cal'):
    spec=read(K/'protocol.json');ip=K/'inputs'/(mod+'.json');assert sha(ip)==spec['inputs'][mod]
    outdir=K/'raw'/mod;rows=read(ip);source=defaultdict(dict);checks={};mass=[]
    assert {r['key'] for r in rows}=={p.stem for p in outdir.glob('*.json')}
    for row in rows:
        rp=outdir/(row['key']+'.json');r=read(rp);tp=rp.with_suffix('.safetensors');vv=load_file(str(tp))
        assert r['pin']==sp and r['tensor_sha']==sha(tp) and set(vv)=={'prefix_U','prefix_A','UU','AA','UA','AU'}
        finite=all(bool(torch.isfinite(v).all()) for v in vv.values())
        assert finite
        witnesses={}
        for lab,orig in zip('UA',row['keys']):
            origpath=F/'raw'/mod/(orig+'.json');vs=load_file(str(origpath.with_suffix('.safetensors')))['logits'];o=read(origpath)
            witnesses[lab]=dict(prefix_ids=o['argmax_ids'][:3]==r['native_prefix'][lab]==row['ext'],prefix_tensors=torch.equal(vs[:3],vv['prefix_'+lab]),score_tensor=torch.equal(vs[3],vv[lab*2]))
        ok=all(all(d.values()) for d in witnesses.values())
        checks[row['key']]=dict(witnesses=witnesses,bitwise_clean=ok,strictly_preceding_glyph_max_abs=r['left_of_glyph_max_abs'],receipt_sha=sha(rp),tensor_sha=r['tensor_sha'])
        sc={tag:score(vv[tag]) for tag in ('UU','AA','UA','AU')};mass.extend(a['Z'] for a in sc.values())
        source[row['sid']]['true' if row['true'] else 'foil']=dict(key=row['key'],usable=ok,scores=sc)
    valid=[];ast={}
    for sid,item in source.items():
        usable=all(a['usable'] for a in item.values())
        if usable:
            margin={lab:item['true']['scores'][lab]['u']-item['foil']['scores'][lab]['u'] for lab in ('UU','AA','UA','AU')}
            co=decompose(margin)
            assert abs(co['total']-co['glyph_average']-co['other_average'])<1e-10
            item.update(margin=margin,effects=co)
            if sid!='anchor':valid.append(co)
        item['usable']=usable
    if len(valid)==16:
        for k in valid[0]:ast[k]=dict(mean=float(np.mean([v[k] for v in valid])),positive=sum(v[k]>0 for v in valid),negative=sum(v[k]<0 for v in valid),zero=sum(v[k]==0 for v in valid))
    out[mod]=dict(targets=len(rows),valid_sources_excluding_anchor=len(valid),panel_effects=ast,panel_validity='complete' if len(valid)==16 else 'incomplete',source_rows=dict(source),minimum_Z=min(mass),same_before_glyph=max(x['strictly_preceding_glyph_max_abs'] for x in checks.values()),clean_history_identity=sum(x['bitwise_clean'] for x in checks.values()),hashes_and_witnesses=checks)
put(K/'results.json',dict(protocol=sp,models=out,formal=False,training=0))
