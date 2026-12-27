"""Count exactly, preserving within-source order. No model calls. Group identical extrema only."""
from pathlib import Path
import sys,os,json,hashlib,math,collections,itertools,time
R=Path(__file__).resolve().parents[1];P=R.parents[1]
assert not os.environ.get('CUDA_VISIBLE_DEVICES') and sys.flags.isolated and __debug__
def h(x):return hashlib.sha256(x).hexdigest()
def read(path,pin=None):
    a=Path(path).read_bytes()
    if pin:assert h(a)==pin
    return json.loads(a)
def emit(path,z):
    raw=(json.dumps(z,indent=1,sort_keys=True,allow_nan=False)+'\n').encode()
    if not path.exists():
        with path.open('xb') as f:f.write(raw)
    assert path.read_bytes()==raw
def pairs(scores,k,current):
    # Extremal ordered subsets in a single source, with multiplicities.
    out=collections.Counter()
    for j in itertools.combinations(range(7),k):
        v=[i for i in j if scores[i]!=None]
        if not v:out[(),()]+=1;continue
        lo=min(scores[i] for i in v);hi=max(scores[i] for i in v) if current else None
        out[(tuple(i for i in v if scores[i]==hi),tuple(i for i in v if scores[i]==lo))]+=1
    assert sum(out.values())==35
    return out
def tally(s,a,b,ref,counts,times):
    # a, b are ordered (high,low) lists with high limited to current.
    if not a[0]:return None
    mx=s[a[0][0]][0]
    l=a[1]
    if b[1] and s[b[1][0]+7][0]<s[l[0]][0]:l=tuple(i+7 for i in b[1])
    if s[l[0]][0]>=mx:return None
    for j in a[0]:
        h1=s[j]
        if h1[1]>2500:continue
        for k in l:
            h2=s[k]
            if h1[3]==h2[3]:continue
            if counts is not None:
                d=h1[1]-h2[1]
                counts['in']+=times
                counts['overlap' if 'd' in ref else 'added']+=times
                counts['past_R']+=times*(k>=7)
                counts['sum']+=d*times;counts['sum_abs']+=abs(d)*times
                counts['near100']+=times*(abs(d)<=100);counts['long_pos']+=times*(d>100)
                counts['longer']+=times*(d>0);counts['long_reject']+=times*(h2[1]>2500)
                counts['gap_1']+=times*(mx-s[k][0]==1)
                counts['gap_total']+=times*(mx-s[k][0])
            return dict(H=h1[2],R=h2[2],h=h1[1],r=h2[1],hi=mx,lo=h2[0],s='Mi' if k<7 else 'M0',d=h1[1]-h2[1])
    return None
def pick_all(scores,offset=False):
    z=[k for k in range(7) if scores[k]!=None]
    if not z:return (),()
    return tuple(k for k in z if scores[k]==max(scores[q] for q in z)),tuple(k for k in z if scores[k]==min(scores[q] for q in z))
def combine(rows,ids=('c3','c4')):
    count=collections.Counter();den=1225*len(ids)
    for r in rows:
        for i in ids:
            for k,b in r[i].items():count[k]+=b
    n=len(rows);success=count['in']
    assert count['overlap']+count['added']==success
    assert count['overlap']+count['lost']==sum(x['current_valid'] for x in rows)*den
    base=sum(x['current_valid'] for x in rows)
    props=['near100','long_pos','longer','long_reject','gap_1','past_R']
    return dict(n=n,sets=n*den,base=base,integers=dict(count),
      current_only=sum(x['current_valid'] for x in rows),both=count['overlap']/den,only_current=count['lost']/den,only_mix=count['added']/den,
      mix=success/den,net=success/den-base,delta_pp=100*(success/den-base)/n,neither=n-base-count['added']/den,
      if_kept={k:count[k]/success for k in props+['sum','sum_abs','gap_total']})
def run():
    folder=R/'checks';spec=read(folder/'past.json')
    src=spec['source'];pair_rows=read(folder/'past-rows.json')
    def full(role):
        fn=next(n for n in src if n.endswith('/1_'+role+'_judgement.json'))
        return read(P/fn,src[fn])
    xx=full('chosen');yy=full('rejected')
    a=time.monotonic();out=[]
    for i,(c,p,r) in enumerate(zip(xx,yy,pair_rows,strict=True)):
        assert c['prompt']==p['prompt'] and h(c['prompt'].encode())==r['q'] and r['i']==i
        ss=[(v,len(text),h(text.encode()),h(text.strip().encode())) for z in (c,p) for v,text in zip(z['scores'],z['responses'],strict=True)]
        assert len(ss)==14
        csc=[v[0] for v in ss[:7]];psc=[v[0] for v in ss[7:]]
        assert all(z==None or 0<=z<=5 for z in csc+psc)
        for lab,t in [('D1',pick_all(psc)),('M1',((),()))]:
            z=tally(ss,pick_all(csc),t,{},None,0)
            if z is None:assert 'reason' in r[lab]
            else:assert z==r[lab]
        one=dict(i=i,single=r['single'],current_valid='d' in r['M1'],category=r['class_id'])
        for n in [3,4]:
            group=collections.Counter()
            x=pairs(csc,n,True);y=pairs(psc,7-n,False)
            for v,s1 in x.items():
                for w,s2 in y.items():
                    result=tally(ss,v,w,r['M1'],group,s1*s2)
                    if result is None and one['current_valid']:group['lost']+=s1*s2
            one['c'+str(n)]=dict(group)
        out.append(one)
    assert len(out)==5000
    result=dict(engine='exact compression on ordered extrema of disjoint seven-slot sources',
       script=h(Path(__file__).read_bytes()),base=h((folder/'past-rows.json').read_bytes()),pins=h((folder/'past.json').read_bytes()),plan=h((P/'analysis'/R.name/'PAST_BUDGET.md').read_bytes()))
    for group,seq in [('all',out),('single',[r for r in out if r['single']])]:
        result[group]={'mixed':combine(seq),'three_current':combine(seq,['c3']),'four_current':combine(seq,['c4'])}
    emit(folder/'fixed-seven-rows.json',out);emit(folder/'fixed-seven.json',result)
    print('seconds',time.monotonic()-a)
    for part in ('all','single'):
        for k,v in result[part].items():print(part,k,v['base'],v['mix'],v['only_mix'],v['only_current'],v['net'],v['if_kept']['sum'])
if __name__=='__main__':run()
