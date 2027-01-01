"""Re-read original blind events only, without calling optimization or projection code."""
import sys,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
from rule import tags,proxy
cpu();guard(False)
q={r['uid']:r['question'] for r in rows(pin(Q))}
pools={r['pool_id']:r for r in rows(pin(POOL))}
routes={r['uid']:r['pool_id'] for r in rows(pin(OLD/'inputs/routing.jsonl'))if r['arm']=='M1'}
wave=read(pin(WAVE))
trace=read(K/'training-lock.json')
assert all(file(D/p)==h for p,h in trace['training'].items())
selected=list(rows(F/'slots-5.jsonl'));raw=list(rows(F/'arm-5.jsonl'));tok=list(rows(F/'tokens-5.jsonl'))
assert len({x['uid']for x in selected})==len(selected)==len(raw)==len(tok)==338
assert [s['uid'] for s in selected]==[u for u in q if u in {s['uid']for s in selected}]
assert collections.Counter(s['uid'][:3]for s in selected)=={'qa3':174,'qa4':164}
keys=[];ds=[];ts=[];bins=collections.Counter();mx=[];champ=0;removed=0
for s,r,t in zip(selected,raw,tok):
    u=s['uid'];p=routes[u]
    assert s['left'][0]==s['right'][0]==p and u==t['uid']==r['uid']==pools[p]['uid']==wave[p]['uid']
    i,j=s['left'][1],s['right'][1]
    (event,)= [e for e in wave[p]['events']if {e['i'],e['j']}=={i,j}]
    assert event['key']==s['key'] and event['side'] in ('hi','extra')
    a,b=event['ab'],event['ba']
    if event['i']==j:a,b=b,a
    assert a>0>b and (a-b)/2==s['margin']>=.30
    x,y=[pools[p]['candidates'][k]['text']for k in (i,j)]
    assert x.strip() and y.strip() and x.strip()!=y.strip() and len(x)<=2100 and len(y)<=2500
    assert [x,y,q[u]]==[r['positive'],r['negative'],r['user']]
    assert list(map(th,(q[u],x,y)))==s['hashes']
    f,g=[proxy(q[u],tags(z))for z in (x,y)]
    assert f<=g and sorted(g-f)==s['removed']
    removed+=bool(f!=g)
    assert s['champion']==(wave[p]['hi']==[i])
    champ+=int(s['champion'])
    d=len(x)-len(y);ds.append(d);assert 1<=abs(d)<=250
    bins[((abs(d)-1)//50,d>0)]+=1
    ts.append(len(t['positive'])-len(t['negative']))
    assert t['prompt'].count(128000)==1 and t['prompt'][0]==128000
    for k in ('positive','negative'):
        assert t[k][-1]==128001 and max(t[k][:-1])<128000
        mx.append(len(t['prompt'])+len(t[k]))
    keys.append('%s/%s/%s\n'%(s['key'],i,j))
w=th(''.join(sorted(keys)))
assert w==WITNESS==trace['selection']['witness']
z=[[bins[i,False],bins[i,True]]for i in range(5)]
assert z==[[34,34]]*4+[[33,33]] and max(mx)<=2560
assert -20*338<=sum(ds)<=0 and -5*338<=sum(ts)<=0 and sum(v>0 for v in ts)<=169
plan=read(F/'schedule-5.json')
assert file(F/'schedule-5.json')==file(OLD/'inputs/schedule-2.json')==read(pin(OLD/'freeze.json'))['files']['inputs/schedule-2.json']
for seed in ('42','43'):
    idx=list(range(338));random.Random(int(seed)).shuffle(idx)
    assert idx==[i for g in plan[seed] for b in g for i in b]
    assert [list(map(len,g))for g in plan[seed]]==[[2]*4]*42+[[2]]
out=dict(witness=w,from_original_events=338,locked_slot_files=True,bins_short_long=z,mean_chars=sum(ds)/338,mean_answer_tokens=sum(ts)/338,more_answer_tokens=sum(v>0 for v in ts),length_max=max(mx),removed=removed,champions=champ,same_schedule_bytes_as_A2=file(F/'schedule-5.json'),no_quality_access=True)
dump(K/'selection-verify.json',out);print(js(out))
