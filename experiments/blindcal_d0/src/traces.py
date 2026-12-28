"""Prepare blinded work products from the sealed first stage. This code cannot select a score."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from jobs import interface
from layout import terminal
from solver import assess,focus
def calculate(ui,g,s,questions,program,human):
    typed={};witness={};chosen={}
    for k,q in sorted(questions.items()):
        if k not in program:
            key=job_id(k,'q',0)
            tape=g[key]['row']['ids']
            block=terminal(ui,tape)
            t=ui.decode(eosfree(tape))
            witness[k]=dict(blind=key,text=t,block=block,classification=human[k]['type'],hard=human[k]['hard'],**focus(t,block,human[k]['hard']))
            continue
        for j in range(4):
            job=job_id(k,'q',j);row=(g if j==0 else s)[job]['row']
            tape=row['ids'];b=terminal(ui,tape);t=ui.decode(eosfree(tape))
            check=assess(q,t,b)
            typed[job]=dict(view=k,sample=j,seed=row['seed'],text=t,block=b,**check)
            if check['checked']:chosen.setdefault(k,job)
    return typed,chosen,witness
def draw(prog,chosen):
    """Stratify by style and family, prefer distinct sources then salted hash."""
    tallies=Counter();styles=Counter();used=set();result=[]
    pending={k for k in chosen if prog[k]['family'] in OLD}
    while pending and len(result)<32:
        def priority(k):
            r=prog[k]
            return (styles[r['style']],r['source']in used,tallies[r['family']],order('review',k))
        k=min(pending,key=priority);pending.remove(k);result.append(k)
        tallies[prog[k]['family']]+=1;styles[prog[k]['style']]+=1;used.add(prog[k]['source'])
    return result,styles,tallies
def packets(ui):
    clear_devices();verify_pin()
    for u in [Q,S]:
        ensure(read(D/'seals/before-comparison.json')['completed'][u]==hashfile(D/'seals'/(u+'.json')))
        ensure(read(D/'seals'/(u+'.json'))['index']==hashfile(D/'seals'/(u+'-index.json')))
    p=read(PRIV/'program.json')
    typed,chosen,focus_info=calculate(ui,read(D/'seals/blind-index.json'),read(D/'seals/sample-index.json'),
                      read(PRIV/'questions.json'),p,read(PRIV/'human.json'))
    ensure(len(typed)==768 and len(focus_info)==32)
    write(D/'seals/text-analysis.json',dict(typed=typed,chosen=chosen,human=focus_info))
    ids,styles,counts=draw(p,chosen)
    packet=[];mapping={}
    for k in ids:
        blind=order('blind-audit-v1',chosen[k])[:20]
        mapping[blind]=chosen[k]
        packet.append(dict(blind_id=blind,question=p[k]['question'],trace=typed[chosen[k]]['text']))
    packet.sort(key=lambda z:order('shuffle',z['blind_id']))
    ensure(len(mapping)==len(packet))
    path=D/'review/packet.jsonl'
    put(path,''.join(compact(z)+'\n'for z in packet),True)
    write(PRIV/'review-map.json',mapping)
    r=dict(packet=hashfile(path),mapping=hashfile(PRIV/'review-map.json'),n=len(packet),style=styles,family=counts,
           sources=len(set(p[k]['source']for k in ids)),protocol=pin(),keys=['blind_id','question','trace'])
    write(D/'seals/audit-draw.json',r)
    print(compact(r))
def votes():
    rp=D/'review/packet.jsonl'
    d=read(D/'seals/audit-draw.json')
    ensure(hashfile(rp)==d['packet']and hashfile(PRIV/'review-map.json')==d['mapping'])
    packet={o['blind_id']:o for o in map(json.loads,rp.read_text().splitlines())}
    votepath=D/'review/votes.jsonl'
    cases=[json.loads(ln)for ln in votepath.read_text().splitlines()]
    ensure(set(packet)=={o['blind_id']for o in cases}==set(read(PRIV/'review-map.json'))and len(cases)==d['n']==len(packet))
    for x in cases:
        ensure(set(x)=={'blind_id','critical','basis'}and type(x['critical'])is bool and len(x['basis'].strip())>=4)
    return dict(n=len(cases),critical=sum(c['critical']for c in cases),packet=d['packet'],votes=hashfile(votepath))
if __name__=='__main__':packets(interface())
