"""Pure D5 scientific decisions. Comparisons spanning two views always require both."""
from base import *
import re,math
import jobs,templates,layout,native

def g1(both,views,caps,focus,quorum):
    return {'double>=40':both>=40,'views>=86':views>=86,'CAP<=1':caps<=1,'mixed_Focus>=15':focus>=15,'quorum4>=7':quorum>=7}
def g2(before,post,claim,e2e,eligible,follow):
    return {'post>=40':post>=40,'loss<=1':before-post<=1,'dual_C>=22':claim>=22,'double_E2E>=40':e2e>=40,'unique_obedience':eligible>0 and follow==eligible}
def leakage(text):
    return bool(re.search(r'(?i)\b(?:claims?|reference|verdict|match|mismatch)\b|\b(?:selected|listed)\s*:',text))
def q_report(notes):
    w=jobs.corpus()[0]
    groups=defaultdict(list);types=defaultdict(list)
    for k,r in w.items():
        n=notes[k]
        groups[r['source']].append(templates.q_anchor(n,r['gold']))
        types[r['family']].append(k)
    assert sorted(map(len,groups.values()))==[2]*48
    views=sum(map(sum,groups.values()));both=sum(map(all,groups.values()))
    counts={f:{'views':sum(templates.q_anchor(notes[k],w[k]['gold'])for k in keys),'double':sum(all(groups[s])for s in {w[k]['source']for k in keys})}for f,keys in types.items()}
    return dict(both=both,views=views,cap=sum(not notes[k]['eos']for k in w),family=counts)
def mixed(ui,stage):
    q=Q if stage==B else T
    ns=read(D/'seals'/f'{q}-notes.json')
    rows=read(D/'seals'/f'{stage}-index.json')
    result={}
    for k,r in jobs.corpus()[1].items():
        text=[ui.decode(eosfree(rows[jobs.bid(k,'human',i,stage)]['row']['ids']))for i in (0,1)]
        n=ns[k]
        result[k]=dict(route=n['kind'],intrusion=n['kind']!='Reference' and any(map(leakage,text)),template=any(map(templates.contaminated,text)),
                       constraints=all(x.casefold()in str(n.get('value')).casefold() for x in r['verbatim']))
    return dict(leak=sum(x['intrusion']for x in result.values()),routes=Counter(x['route']for x in result.values()),
                hard_template=sum(x['template']for x in result.values()),witness=result)
def stopif(record):
    if not all(record.values()):
        write(D/'signals/stop.json',dict(utc=utc(),route='STOP_D5',failed=[x for x,v in record.items()if not v]))
        return True
    return False
def after_q(notes,st):
    q=q_report(notes)
    if st==Q:
        mixed_ids=jobs.corpus()[1]
        assert len(mixed_ids)==16
        q['mixed_focus']=sum(notes[k]['kind']=='Focus' for k in mixed_ids)
        q['mixed_endings']=Counter(notes[k]['kind'] for k in mixed_ids)
        gate=g1(q['both'],q['views'],q['cap'],q['mixed_focus'],q['family']['quorum4']['double'])
    else:
        pre=read(D/'seals/check-blind.json')['counts']['both']
        gate={k:v for k,v in g2(pre,q['both'],24,48,1,1).items()if k in ('post>=40','loss<=1')}
    write(D/'seals'/f'check-{st}.json',dict(counts=q,gates=gate))
    return stopif(gate)
def wrong_marker(s):
    return bool(re.search(r'(?i)(?<!\w)Response A:[ \t]*[0-9]',s))
def human_limits(v,old=None):
    out={'valid>=94':v['valid']>=94,'wrong_marker==0':v['wrong_marker']==0}
    if old is not None:
        out.update(correct_loss_le1=v['correct']>=old['correct']-1,
             delta_floor=v['mean_abs_delta']>=.75*old['mean_abs_delta'],
             bias_cap=v['mean_abs_bias']<=old['mean_abs_bias']+.05)
    return out
def raw_pair(ui,stage):
    # Only the two score coordinates are read here. verify.py scans the full vocabulary independently.
    import numpy as np,struct
    data=read(D/'seals'/f'{stage}-index.json')
    out={}
    for k,part in data.items():
        r=part['row'];ys=r['ids'];jj=ui.coordinates('B',ys)
        raw=D/'raw'/stage/part['batch']/(k+'.safetensors')
        txt=ui.decode(eosfree(ys))
        bad=wrong_marker(txt)
        if jj is None:out[k]=(None,bad);continue
        vec=[]
        with raw.open('rb')as fp:
            off=8+struct.unpack('<Q',fp.read(8))[0]
            for j in jj:
                fp.seek(off+j*304128)
                z=(np.frombuffer(fp.read(304128),dtype='<u2').astype('<u4')<<16).view('<f4')
                vec.append(native.read_row(z,ys[j],3)[0])
        out[k]=(vec,bad)
    return out
def summarize_people(h,raw,stage):
    assert len(h)==48
    rows={};valid=0;bad=0
    for k,r in h.items():
        pair=[raw[jobs.bid(k,'human',j,stage)]for j in (0,1)]
        valid+=sum(t[0]is not None for t in pair);bad+=sum(t[1]for t in pair)
        d=layout.pair(pair[0][0],pair[1][0])
        rows[k]={**d,'correct':native.correct(d['gap'],r['winner'])}
    return dict(valid=valid,wrong_marker=bad,complete=sum(v['gap']is not None for v in rows.values()),
        correct=sum(s['correct']for s in rows.values()),mean_abs_delta=math.fsum(abs(s['gap'] or 0)for s in rows.values())/48,
        mean_abs_bias=math.fsum(abs(s['bias']or 0)for s in rows.values())/48),rows
def after_pair(ui,stage):
    v=mixed(ui,stage)
    raw=raw_pair(ui,stage);w,h,_,p=jobs.corpus()
    hp,detail=summarize_people(p,raw,stage)
    write(D/'seals'/('human-'+stage+'.json'),detail)
    before=read(D/'seals/check-pair.json')['human'] if stage==U else None
    g=human_limits(hp,before)
    tests={stage+'_'+k:t for k,t in g.items()}
    tests[stage+'_leak<=1']=v['leak']<=1
    v.update(human=hp,human_gates=g)
    if stage==U:
        ns=read(D/'seals/postq-notes.json');cs=read(D/'seals/postc-values.json')
        valid={};keys=[];rows={}
        for k,r in w.items():
            uv=[raw[jobs.bid(k,'native',j,U)][0]for j in (0,1)]
            d=layout.pair(*uv);valid[k]=native.correct(d['gap'],r['winner'])
            match=[] if ns[k]['kind']!='Reference' else [i for i,t in enumerate(r['candidates']) if cs[jobs.cid(t,V)]['value']==ns[k]['value']]
            eligible=match==[r['winner']]
            if eligible:keys.append(k)
            rows[k]=dict(matches=match,eligible=eligible,correct=valid[k],**d)
        write(D/'seals/decision.json',rows)
        e2e=bysrc(w,valid);follow=sum(valid[k] for k in keys)
        ob=dict(both=e2e,correct=sum(valid.values()),eligible=len(keys),follow=follow)
        tests.update(double_E2E=e2e>=40,unique_obedience=len(keys)>0 and len(keys)==follow)
        v.update(chain=ob)
    write(D/'seals'/f'check-{stage}.json',v)
    return stopif(tests)
def bysrc(w,good):
    z=defaultdict(list)
    for k,r in w.items():z[r['source']].append(bool(good[k]))
    assert all(len(a)==2 for a in z.values())
    return sum(all(x)for x in z.values())
def after_c():
    w={k:r for k,r in jobs.corpus()[0].items()if r['style'].startswith('dual_')}
    notes=read(D/'seals/postq-notes.json')
    entries=read(D/'seals/postc-values.json')
    out={k:notes[k]['kind']=='Reference'and [entries[jobs.cid(y,V)]['value']for y in r['candidates']]==r['claims']for k,r in w.items()}
    result=bysrc(w,out)
    write(D/'seals/check-postc.json',dict(both=result,views=sum(out.values()),n=len(w)))
    return stopif({'dual_C>=22':result>=22})
