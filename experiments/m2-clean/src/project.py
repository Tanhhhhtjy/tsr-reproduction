"""Project only M1 routes, question, seven raw candidates and measured edges. Never open outcome data."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
from isolate import restrict
def project():
    cpu()
    route=OLD/'inputs/routing.jsonl'
    allowed=[route,Q,POOL,WAVE]
    abi=restrict([*allowed,HERE,sys.prefix,'/usr/lib','/lib','/etc/ld.so.cache','/dev/null',F/'m1-visible.jsonl',K/'projection.json'])
    guard(allow_meta=False)
    for p in allowed:pin(p)
    r=list(rows(route))
    assert len(r)==1536 and all(set(a)=={'uid','pool_id','scores','selected','arm'} for a in r)
    ids={a['uid']:a['pool_id'] for a in r if a['arm']=='M1'}
    q={a['uid']:a['question'] for a in rows(Q)}
    assert set(q)==set(ids) and len(set(q.values()))==len(set(ids.values()))==768
    ps={a['pool_id']:a for a in rows(POOL)};w=read(WAVE)
    assert set(ps)==set(w) and len(w)==3072
    visible=[]
    for u,t in q.items():
        p=ids[u];b=ps[p];v=w[p]
        assert set(b)=={'uid','pool_id','question','candidates'} and b['question']==t
        assert v['uid']==b['uid']==u and v['pool_id']==p
        assert len(b['candidates'])==7 and all(set(y)=={'slot','text'} and y['slot']==i for i,y in enumerate(b['candidates']))
        ev=[{k:e[k]for k in ['i','j','wave','side','ab','ba','order','delta','key','winner']} for e in v['events']]
        visible.append(dict(uid=u,pool=p,q=t,texts=[v0['text'] for v0 in b['candidates']],slots=v['seed_order'],champ=v['hi'],edges=ev))
    buf=''.join(js(x)+'\n'for x in visible)
    put(F/'m1-visible.jsonl',buf.encode())
    dump(K/'projection.json',dict(sources={str(p):PINS[p]for p in allowed},ordered_by='questions.jsonl (as A2)',landlock=abi,n=len(q),edges=sum(len(x['edges']) for x in visible),projection=th(buf)))
    print('Blind projection',len(visible),th(buf),flush=True)
if __name__=='__main__':project()
