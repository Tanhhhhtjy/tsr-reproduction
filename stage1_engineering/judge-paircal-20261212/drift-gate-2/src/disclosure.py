"""Replay old orders only; no score from the new monitoring cohort is used."""
from common import *
import gate
import numpy as np
from tokenizers import Tokenizer
from collections import Counter
def old():
    f=V/'final-stop.json';must(digest(f)==rd(P/'summary.json')['independent_sha256'])
    refs={(s,k):(rc,lg) for s,k,rc,lg in rd(f)['bindings']}
    origins=rd(EL/'locations.json'); old=rd(V/'drift.json')
    tokfile=E/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'
    tk=Tokenizer.from_file(str(tokfile));dec=lambda ids:tk.decode(ids,skip_special_tokens=False)
    domains={};targets={};truth={};before={};after={};styles={}
    for row in old['records']:
        k=row['id'];o=row['order']; key=k+'/'+o
        domains[k]=row['kind'];targets[k]=row['winner'];styles[k]=row.get('style','human')
        if row['kind']=='program':truth[k]=dict(gold=row['gold'],foil=row['foil'])
        for bank,tab,arm in [(origins[key]['bank'],before,'before'),('drift_online',after,'after')]:
            root=RUN/'raw'/bank/h(key.encode());p=root/'receipt.json';lg=root/'logits.safetensors'
            must((digest(p),digest(lg))==refs[bank,key])
            rec=rd(p)['packed']['data']; r=gate.decoded(rec,dec)
            must(h(r['text'].encode())==row[arm]['body'])
            raw=lg.read_bytes(); off=int.from_bytes(raw[:8],'little')+8
            a=np.frombuffer(raw,dtype='<u2',offset=off)
            v=(a.astype('<u4')<<16).view('<f4').reshape(2,-1).astype('float64')
            must(v.shape==(2,152064) and np.isfinite(v).all() and (v.argmax(1)==np.array(r['digits'])+15).all())
            p1=np.exp(v-v.max(1,keepdims=True));q=np.exp((v[:,15:21]-v[:,15:21].max(1,keepdims=True))/3)
            must(np.allclose(p1[:,15:21].sum(1)/p1.sum(1),r['Z'],rtol=0,atol=2e-12))
            must(np.allclose(q@np.arange(6)/q.sum(1),r['u'],rtol=0,atol=2e-12))
            tab[key]=r
    must(not set(domains).intersection(t['key'] for t in rd(OUT/'inputs/sample.json')))
    d=gate.historical(domains,targets,truth,before,after)
    # Independent check using the actual frozen parent predicate, including the discrete comparisons.
    from runtime import eligibility
    for k in truth:
        for tab,arm in [(before,'before'),(after,'after')]:
            sides=[dict(digits=tab[k+'/'+o]['digits'],u=tab[k+'/'+o]['u'],body=tab[k+'/'+o]['text']) for o in gate.ORDERS]
            why=eligibility('program',targets[k],*sides,truth[k]['gold'],truth[k]['foil'])
            must(sorted(why)==sorted(d['pairs'][k][arm]['vetoes']),'inherited admission differs')
    d.update(old_result='STOP_D0_ZERO_FIT',notes='Illustrative replay: historical 16 pairs per domain, no duplication, integer limits unchanged, rate and length denominators actual. Not eligible for the 32+32 check.',
        total_mass_positions=256,source=digest(V/'drift.json'),ordinary_eligibility_crosschecks=32,exposed_old_BTs=['0158'],gate_n=32,actual_n=16)
    for k,r in d['pairs'].items():
        r['style']=styles[k]
        for a,tab in [('before',before),('after',after)]:
            sides=[tab[k+'/'+o] for o in gate.ORDERS]
            r[a]['tied_orders']=sum(z['digits'][0]==z['digits'][1] for z in sides)
            r[a]['min_Z']=min(min(z['Z']) for z in sides)
            r[a]['basic']=int(all(z['body'] and z['text'].strip() and min(z['Z'])>=.9 for z in sides))
    seal('checks/old-disclosure.json',d)
    print('Historical (not admission):',d['illustrative_only'],d['reasons'],d['before'],d['after'])
    print(d['stats'])
if __name__=='__main__':old()

