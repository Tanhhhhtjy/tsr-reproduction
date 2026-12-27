"""Can length changes also occur in rows never included in a complete update? All text stays in memory."""
from pathlib import Path
import math,sys,collections,statistics,unicodedata
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
take(A/'TAIL.md','4b684f33aa1d63feae03c5de3cc2841dc71660f1b838700ceb1d535e55188779')
S=ROOT/'src/frozen/src'
take(S/'score_validation.py','914eaa458b88a09b22b3f074a5eb55b5fc37c04eb6bcfc06643e5ddd2f44fdb9')
sys.path.insert(0,str(S))
from score_validation import extract_score
def h(s):return sha(s.encode())
def get(stage):
    prefix=f'data/iter{stage}/{stage}_'
    rule={}
    for role,tag,model in [('current','chosen_judgement',f'M{stage}'),('future-response','future_response',f'Mf{stage}'),('future-judge','future_judgement',f'M{stage}')]:
        keys=f'logs/iter{stage}-{role}'
        meta=json.loads(origin(f'{keys}.merged.json'))
        assert meta['files'][str(B/(prefix+tag+'.json'))]==ORIG[prefix+tag+'.json']
        opts=[]
        for j in range(8):
            rec=json.loads(origin(f'{keys}.shard{j}.json'));a=rec['argv'];arg=lambda x:a[a.index('--'+x)+1]
            assert rec['exit']==0 and arg('model')==str(B/'models'/model)and arg('shard')==str(j)
            assert arg('vllm_seed')==str(42+j)and arg('seed')=='42'and arg('nshards')=='8'
            opts.append(arg('input'))
        assert len(set(opts))==1
        check=meta['calls']
        for x in check:
            assert x['temperature']==(0. if x['kind']=='self_judge'else 1.)and x['max_tokens']==1024 and x['top_p']==1.
        z=[r for r in check if r['kind']=='response_generation']
        if role!='future-judge':assert len(z)==8 and sum(w['requests']for w in z)==35000
        rule[role]=dict(model=model,input=h(opts[0]),calls=len(check),n_generated=sum(w['requests']for w in z),input_tokens=[x['input_tokens']for x in z])
    assert rule['current']['input']==rule['future-response']['input']
    assert rule['current']['input_tokens']==rule['future-response']['input_tokens']
    pair=[json.loads(origin(prefix+k+'.json'))for k in ('chosen_judgement','future_judgement')]
    assert all(len(p)==5000 for p in pair)
    return pair,rule
def dp(values,n):
    counts=collections.Counter(values);N=len(values)
    # Coefficients of product (1+y*x^v)^m for each observed value v occurring m times.
    ways=[collections.defaultdict(int)for _ in range(n+1)];ways[0][0]=1
    for v,c in sorted(counts.items()):
        for t in range(n-1,-1,-1):
            if not ways[t]:continue
            for k in range(1,min(c,n-t)+1):
                mul=math.comb(c,k);add=ways[t+k]
                for s,g in ways[t].items():add[s+v*k]+=g*mul
    w=dict(ways[n]);assert sum(w.values())==math.comb(N,n)
    return w
def null(rows):
    vals=[r['change']['over']for r in rows];obs=[r['change']['over']for r in rows if not r['assigned']]
    n=len(obs);N=len(vals)
    if not n:return {}
    w=dp(vals,n);z=sum(w.values());y=sum(obs);T=sum(vals)
    assert sum(k*v for k,v in w.items())*N==T*n*z
    def gap(x):return (x*N-T*n)/(n*(N-n))
    def q(at):
        total=0
        for v in sorted(w):
            total+=w[v]
            if 40*total>=at*z:return v
    v=sum(m for k,m in w.items()if abs(k*N-T*n)>=abs(y*N-T*n))
    return dict(n_retained=N,n_tail=n,tail_sum=y,overall_sum=T,tail_minus_rest=gap(y),two_sided=v/z,
             numerator=str(v),denominator=str(z),q95_difference=[gap(q(a))for a in [1,39]],distribution=w)
def info(r,base):
    assert len(r['responses'])==len(r['scores'])==len(r['judgments'])==7
    options=[]
    for text,pri,judge in zip(r['responses'],r['scores'],r['judgments'],strict=True):
        sc=extract_score(judge)[0]
        assert sc==pri
        options.append((text,sc))
    clean=set(t.strip()for t,v in options if t.strip()and len(t)<=2500)
    useful=set(t.strip()for t,v in options if v is not None and v>=base['score'] and t.strip()and len(t)<=2500 and t.strip()!=base['strip_R'])
    return dict(over=sum(len(t)>2500 for t,v in options),total=sum(len(t)for t,v in options),size=len(clean),at_least=len(useful),
       best=max(v for t,v in options if v is not None),exact_H=sum(h(t)==base['H']for t,v in options),exact_R=sum(h(t)==base['R']for t,v in options))
def roll(z):
    n=len(z)
    by={}
    for x in z[0]['before']:
        a=[r['before'][x]for r in z];b=[r['after'][x]for r in z];d=[r['change'][x]for r in z]
        by[x]=dict(before=sum(a),after=sum(b),net=sum(d),average=sum(d)/n,median=statistics.median(d),increase=sum(k>0 for k in d),
                 decrease=sum(k<0 for k in d),same=d.count(0),hash_only=True)
        if x in ('over','best'):
            by[x].update(early=collections.Counter(a),late=collections.Counter(b),histogram=collections.Counter(d))
    return dict(prompts=n,slots=7*n,measures=by)
def compute(stage,historical):
    (oldgroup,post),configs=get(stage)
    qkeys=collections.Counter(h(z['prompt'])for z in oldgroup)
    canonical=lambda s:h(' '.join(unicodedata.normalize('NFKC',s).casefold().split()))
    ten=collections.Counter(canonical(z['prompt'])for z in oldgroup)
    seen={r['q'] for r in historical if r['step']}
    assert len({r['i']for r in historical})==len(historical)
    data=origin(f'data/iter{stage}/D1/train.json').splitlines()
    result=[]
    for r in historical:
        i=r['i'];q=oldgroup[i];v=post[i];raw=json.loads(data[r['j']])
        assert q['prompt']==v['prompt']==raw['prompt'] and h(q['prompt'])==r['q'] and r['score']>0
        assert h(raw['chosen'][-1]['content'])==r['H'] and h(raw['rejected'][-1]['content'])==r['R']
        v0={**r,'strip_R':raw['rejected'][-1]['content'].strip()}
        current=info(q,v0);later=info(v,v0)
        empty_H=not raw['chosen'][-1]['content'].strip();empty_R=not v0['strip_R']
        assert (current['at_least']>0 or empty_H) and current['best']==r['score']
        result.append(dict(i=i,j=r['j'],assigned=r['step']is not None,covered=qkeys[r['q']],unique=ten[canonical(q['prompt'])]==1,
              empty_H=empty_H,empty_R=empty_R,any_exposure=r['q']in seen,before=current,after=later,change={k:later[k]-current[k] for k in current}))
    def report(z):return dict(full=roll(z),used=roll([r for r in z if r['assigned']]),tail=roll([r for r in z if not r['assigned']]),exchangeable=null(z))
    assert (sum(r['empty_H']for r in result),sum(r['empty_R']for r in result))==[(3,7),(0,4)][stage]
    s=report(result)
    d=report([r for r in result if r['unique']])
    print('round',stage,'tail entries seen in training prompt',sum(r['any_exposure']and not r['assigned']for r in result))
    for key,z in [('all',s),('unique',d)]:
        for which in ('tail','used'):
            w=z[which];a=w['measures']
            print(key,which,w['prompts'],*[f"{k}={a[k]['before']}->{a[k]['after']}"for k in ['over','total','size','at_least','best']],'moved+',a['over']['increase'],'-',a['over']['decrease'])
        print('tail vs rest',{k:z['exchangeable'][k]for k in ['tail_minus_rest','two_sided','q95_difference']})
    return result,dict(primary=s,unique=d,aligned=0+sum(r['any_exposure']and not r['assigned']for r in result),generation=configs)
def main():
    early=json.loads(take(C/'prior-order.json',load('prior-order-evidence')['rows']))['Mf0']
    z=json.loads(take(C/'schedule.json',load('sealed')['expected_order_digest']))
    oldrows=old('bridge','checks/cross-rows.json')
    late=[]
    for x in z:
        i=x['i'];meta=oldrows[i]['D1'];assert i==oldrows[i]['i']
        late.append(dict(**x,H=meta['H'],R=meta['R'],score=meta['hi'],q=''))
    raw=origin('data/iter1/D1/train.json').splitlines()
    for x in late:x['q']=h(json.loads(raw[x['j']])['prompt'])
    res={};rinfo={}
    for st,t in enumerate([early,late]):
        res[st],rinfo[st]=compute(st,t)
    make('tail',dict(rounds=rinfo,rows=make('tail-rows',res),input_pins=files,code=scripts('tail.py')))
main()
