"""Count violations of a single monotone preference change under adversarially favorable assignments."""
import sys,collections,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
take(A/'LENGTH_BOUND.md','b036617ef042aa847de6cd5018efd3a02e99dc21a8806e3cfa43ff70fceb1e6a')
stats=json.loads(take(C/'earlier-rows.json',load('earlier')['raw_rows']))
prior=json.loads(take(C/'prior-order.json',load('prior-order-evidence')['rows']))
now=json.loads(take(C/'schedule.json',load('sealed')['expected_order_digest']))
prev={r['i']:r for r in old('length','checks/pairs.json')}
def get(arm):
    rows=[]
    for y in (now if arm=='Mf1' else prior[arm]):
        if not y['step']:continue
        if arm=='Mf1':
            q=prev[y['i']];assert q['j']==y['j']
            c=q['d'];tok=y['H_tokens']-y['R_tokens'];mix=q['s']=='M0'
        else:
            c=y['letters'][0]-y['letters'][1];tok=y['lengths'][1]-y['lengths'][2];mix=y['source']=='Mf'
        rows.append(dict(i=y['i'],d=c,t=tok,mix=mix,step=y['step'],rank=y['rank']))
    assert len(rows)==len(stats[arm])*32
    return rows
def possible(x,mode,dr):
    if 'same' in mode and x['mix']:return True
    c=x['d']*dr;t=x['t']*dr
    if mode.startswith('char'):return c>0
    if mode.startswith('token'):return t>0
    if mode.startswith('either'):return max(c,t)>0
    assert mode.startswith('buffer')
    return not (c<=-100 and t<=-16)
def branch(arm):
    active=get(arm);sub=[z for z in active if z['rank']==0]
    out=[]
    for r in stats[arm]:
        step=r['step'];block=sub[(step-1)*4:step*4];assert len(block)==4 and all(a['step']==step for a in block)
        c=r['k'];tests={}
        for mode in ['char','token','either','buffer','char_same','token_same','either_same','buffer_same']:
            n=[sum(possible(z,mode,t)for z in block)for t in [1,-1]]
            d=[max(0,c-q)for q in n]
            tests[mode]=dict(max_allowed=n,min_outside=d,minimum=min(d))
        out.append(dict(step=step,k=c,rows=block,tests=tests))
    rep={}
    for k in out[0]['tests']:
        v=[x['tests'][k]for x in out]
        rep[k]=dict(at_least=sum(z['minimum']for z in v),violating_steps=sum(z['minimum']>0 for z in v),
          violating_steps_all_four=sum(z['minimum']>0 and q['k']==4 for z,q in zip(v,out)),
          positions_all_four=sum(z['minimum']for z,q in zip(v,out) if q['k']==4),
          long_only=sum(z['min_outside'][0] for z in v),short_only=sum(z['min_outside'][1] for z in v),
          violating_step_ids=[q['step']for z,q in zip(v,out)if z['minimum']])
    def basic(arr):
        return dict(n=len(arr),d=statistics.mean(z['d']for z in arr),t=statistics.mean(z['t']for z in arr),
                    longer=sum(z['d']>0 for z in arr),shorter=sum(z['d']<0 for z in arr),tokens_longer=sum(z['t']>0 for z in arr),
                    tokens_shorter=sum(z['t']<0 for z in arr),same=sum(not z['mix'] for z in arr))
    q=dict(all_positions=basic(active),local=basic(sub),steps=len(out),positive=sum(r['k']for r in out),tests=rep)
    print(arm,'active',q['all_positions'],'local',q['local'],'k',q['positive'])
    for m,u in rep.items():print(m,*[u[k]for k in ['long_only','short_only','at_least','violating_steps','violating_steps_all_four','positions_all_four']])
    return q,out
def main():
    x={};y={}
    for a in ('Mf0','M1','Mf1'):x[a],y[a]=branch(a)
    make('length-bound',dict(arms=x,steps=make('length-bound-rows',y),pins=files,code=scripts('length_bound.py')))
main()
