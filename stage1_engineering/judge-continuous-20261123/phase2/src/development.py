import collections, hashlib, math, statistics as st, sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from runtime import base,prompt_hash,frozen
from common import turns,read_rows
from judgment import pair
from public import summarize,decision,consistent
from validation import boot_paired,margin
from dev_record import measure
from layout import band
from peft import PeftModel
import torch
def adapter(arm):
    d=arm_dir(arm);fit=load(d/'fit.json');m=verified_state(d)
    assert m==fit['checkpoint'] and m['step']==1277
    return d/m['path']
def attach_candidate(model,arm):
    return PeftModel.from_pretrained(model,str(adapter(arm)),is_trainable=False).eval()
def evaluate(arm):
    isolate('public')
    frozen();start=time.time();d=arm_dir(arm);schedule=load(B/'schedule.json');sel=schedule['validation_direct'];source=read_rows()
    model,tok=base();model=attach_candidate(model,arm)
    by={k:[] for k in ['all','near','short','long','single','multi']};result=[]
    for no,i in enumerate(sel,1):
        item=source[i];w=1 if item['preference_strength']<0 else 2
        delta=len(item[f'response_{w}'])-len(item[f'response_{3-w}'])
        dest=d/'public'/f'{i}.json'
        if not dest.exists():
            raw=pair(model,tok,item)
            put(dest,dict(row=i,winner=w,prompt_sha256=prompt_hash(item),winner_length='shorter' if delta<0 else 'longer' if delta>0 else 'equal',abs_preference=abs(item['preference_strength']),multiturn=len(turns(item['prompt']))>1,**raw,prediction=decision(raw),margin=margin(*raw['logits']),agreement=consistent(raw)))
        r=load(dest);ref=load(OLD/'public/B0'/f'{i}.json')
        assert all(r[k]==ref[k] for k in ['row','winner','prompt_sha256','winner_length','abs_preference','multiturn'])
        odds=[]
        for j,o in enumerate(r['orders']):
            assert o['flip']==bool(j) and o['prefix_sha256']==ref['orders'][j]['prefix_sha256']
            z=sum(math.exp(o[k]-o['log_normalizer']) for k in ['a','b'])
            assert math.isclose(z,o['z_ab'],abs_tol=1e-12);odds.append(o['a']-o['b'])
        assert r['logits']==[o[k] for o in r['orders'] for k in ('a','b')]
        m=(odds[0]-odds[1])/2;bias=sum(odds)/2
        assert r['margin']==m and r['prediction']==(1 if m>0 else 2 if m<0 else 0) and r['agreement']==int(odds[0]*odds[1]<0)
        y=1 if w==1 else -1
        e=dict(ok=r['prediction']==w,agree=bool(r['agreement']),low=abs(m)<math.log(3),abs_b=abs(bias),ym=y*m,both_wrong=y*odds[0]<0 and y*odds[1]>0,ab_ok=y*odds[0]>0,ba_ok=y*odds[1]<0)
        for k in ['all','short' if delta<0 else 'long','multi' if r['multiturn'] else 'single']+(['near'] if band(item)=='near' else []):by[k].append(e)
        result.append(r)
        if no%10==0:progress_step(d,no,290,phase='public')
    rec=measure(d/'public');dv=rec['dev']
    assert (sum(x['ok'] for x in by['all']),sum(x['agree'] for x in by['all']))==(dv['ok'],dv['agree'])
    for name in ('short','long','near'):assert sum(x['ok'] for x in by[name])==dv[name+'_ok']
    reference={}
    for name in ('B0','B1'):
        ref=[load(OLD/'public'/name/f'{i}.json') for i in sel]
        reference[name]=dict(accuracy=boot_paired([decision(r)==r['winner'] for r in ref],[r['prediction']==r['winner'] for r in result]),agreement=boot_paired([consistent(r) for r in ref],[consistent(r) for r in result]))
        assert reference[name]['accuracy']==rec['paired_gains'][name]
    bins={}
    for k,items in by.items():
        kept=[v for v in items if not v['low']]
        bins[k]=dict(n=len(items),kept=len(kept),kept_ok=sum(v['ok'] for v in kept),stable_wrong=sum(v['both_wrong'] for v in items),stable_wrong_kept=sum(v['both_wrong'] for v in kept),ab_ok=sum(v['ab_ok'] for v in items),ba_ok=sum(v['ba_ok'] for v in items),mean_abs_bias=st.mean(v['abs_b'] for v in items),mean_signed_margin=st.mean(v['ym'] for v in items))
    rec.update(verified=True,forced=summarize(result),bins=bins,paired=reference,readout_hashes={str(i):sha(d/'public'/f'{i}.json') for i in sel},wall_s=time.time()-start,peak_GiB=torch.cuda.max_memory_allocated()/2**30,adapter=sha(adapter(arm)/'adapter_model.safetensors'))
    if arm=='OL':
        each={a:[int(r['prediction']==r['winner']) for r in [load((OLD/'public'/'B1' if a=='B1' else arm_dir(a)/'public')/f'{i}.json') for i in sel]] for a in ['O','L','OL','B1']}
        rec['factorial']={a:boot_paired(each[a],each['OL']) for a in ('O','L')}
        rec['factorial']['interaction']=boot_paired([o+l for o,l in zip(each['O'],each['L'])],[ol+b for ol,b in zip(each['OL'],each['B1'])])
    put(d/'development.json',rec)
if __name__=='__main__':evaluate(sys.argv[1])
