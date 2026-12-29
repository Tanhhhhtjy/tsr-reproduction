"""Pure D4 scientific decisions. Comparisons spanning two views always require both."""
from base import *
import re,math
import jobs,templates,layout,native

def g1(both,views,caps,focus):
    return {'double>=40':both>=40,'views>=86':views>=86,'CAP<=1':caps<=1,'mixed_Focus>=14':focus>=14}
def g2(before,post,claim,e2e):
    return {'post>=40':post>=40,'loss<=1':before-post<=1,'dual_C>=22':claim>=22,'double_E2E>=39':e2e>=39}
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
        result[k]=dict(route=n['kind'],intrusion=any(map(leakage,text)),template=any(map(templates.contaminated,text)),
                       constraints=all(x.casefold()in str(n.get('value')).casefold() for x in r['verbatim']))
    return dict(leak=sum(x['intrusion']for x in result.values()),routes=Counter(x['route']for x in result.values()),
                hard_template=sum(x['template']for x in result.values()),witness=result)
def stopif(record):
    if not all(record.values()):
        write(D/'signals/stop.json',dict(utc=utc(),route='STOP_D4',failed=[x for x,v in record.items()if not v]))
        return True
    return False
def after_q(notes,st):
    q=q_report(notes)
    if st==Q:
        mixed_ids=jobs.corpus()[1]
        assert len(mixed_ids)==16
        q['mixed_focus']=sum(notes[k]['kind']=='Focus' for k in mixed_ids)
        q['mixed_endings']=Counter(notes[k]['kind'] for k in mixed_ids)
        gate=g1(q['both'],q['views'],q['cap'],q['mixed_focus'])
    else:
        pre=read(D/'seals/check-blind.json')['counts']['both']
        gate={k:v for k,v in g2(pre,q['both'],24,48).items()if k in ('post>=40','loss<=1')}
    write(D/'seals'/f'check-{st}.json',dict(counts=q,gates=gate))
    return stopif(gate)
def after_pair(ui,stage):
    v=mixed(ui,stage)
    write(D/'seals'/f'check-{stage}.json',v)
    return stopif({'mixed_intrusion_'+stage+'<=1':v['leak']<=1})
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
