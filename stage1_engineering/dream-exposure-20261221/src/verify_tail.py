"""Second source pass plus Newton's identities for the exact without-replacement reference."""
import os,sys,math,hashlib,json,re,collections,unicodedata
from pathlib import Path
assert sys.flags.isolated and __debug__ and not os.environ['CUDA_VISIBLE_DEVICES']
R=Path(__file__).resolve().parents[1];C=R/'checks';B=R.parent/'judge-stage1-20261119/rebuild/run'
def h(x):return hashlib.sha256(x if isinstance(x,bytes)else x.encode()).hexdigest()
load=lambda x:json.loads(x.read_bytes())
s=load(C/'tail.json');rows=load(C/'tail-rows.json')
assert h((C/'tail-rows.json').read_bytes())==s['rows']
for p,z in s['input_pins'].items():assert h((R.parents[1]/p).read_bytes())==z
def recalc(ref,entries):
    u=[x['change']['over']for x in entries if not x['assigned']]
    N=len(entries);m=len(u);t=sum(u);z=collections.Counter(a['change']['over'] for a in entries)
    T=sum(k*v for k,v in z.items())
    f=[{0:1}]
    for j in range(1,m+1):
        nxt=collections.Counter()
        for w in range(1,j+1):
            for l,n in z.items():
                for p,v in f[j-w].items():
                    nxt[p+w*l]+=(-1 if w%2==0 else 1)*v*n
        assert all(x>=0 and x%j==0 for x in nxt.values())
        f.append({k:n//j for k,n in nxt.items()if n})
        assert sum(f[-1].values())==math.comb(N,j)
    v=f[m];assert {int(a):b for a,b in ref['distribution'].items()}==v
    p=sum(n for k,n in v.items()if abs(k*N-T*m)>=abs(t*N-T*m))
    assert p==int(ref['numerator']) and int(ref['denominator'])==math.comb(N,m)
    assert ref['two_sided']==p/math.comb(N,m)
    assert abs(t/m-(T-t)/(N-m)-ref['tail_minus_rest'])<1e-12
    def quant(i):
        z=0
        for k in sorted(v):
            z+=v[k]
            if 40*z>=i*math.comb(N,m):return k/m-(T-k)/(N-m)
    assert all(abs(quant(i)-x)<1e-12 for i,x in zip([1,39],ref['q95_difference'],strict=True))
    return len(v)
def mark(a):
    if not isinstance(a,list)or len(a)!=1 or type(a[0])is not str:return None
    f=re.findall(r'(?i)\bscore:\s*(\S+)',a[0])
    if len(f)!=1:return None
    k=f[0].strip('*'+chr(96)).rstrip('.,;')
    if re.fullmatch(r'[+-]?(?:\.\d+|\d+(?:\.\d*)?)',k):
        t=float(k)
        if 0<=t<=5:return t
    return None
def calculate(a,H,F,score):
    n=a['responses'];valid=[mark(y)for y in a['judgments']];sz=list(map(len,n))
    assert len(n)==7 and valid==a['scores']
    counts=collections.Counter(t.strip()for t in n if t.strip()and len(t)<=2500)
    eligible={t.strip()for t,s in zip(n,valid)if s is not None and s>=score and len(t)<=2500}
    eligible.discard('');eligible.discard(F.strip())
    return dict(over=7-sum(l<=2500 for l in sz),total=sum(sz),size=len(counts),at_least=len(eligible),
        best=max(m for m in valid if m is not None),exact_H=n.count(H),exact_R=n.count(F))
out={}
for j in '01':
    p=B/f'data/iter{j}'
    a0=load(p/f'{j}_chosen_judgement.json')
    a1=load(p/f'{j}_future_judgement.json')
    records=[json.loads(x)for x in(p/'D1/train.json').read_bytes().splitlines()]
    assert len(records)==len(rows[j])
    norm=lambda v:' '.join(unicodedata.normalize('NFKC',v).casefold().split())
    cn=collections.Counter(norm(t['prompt'])for t in a0)
    positions=load(C/'prior-order.json')['Mf0'] if j=='0'else load(C/'schedule.json')
    assert len(positions)==len(records)==len({q['j']for q in positions})
    used={q['j'] for q in positions[:len(positions)//32*32]};known={records[i]['prompt']for i in used}
    checked=0;count=0
    for q,x in zip(rows[j],positions,strict=True):
        i=x['i'];c=q['j'];orig=records[c]
        assert q['i']==i and c==x['j']and q['assigned']==(c in used)
        assert a0[i]['prompt']==a1[i]['prompt']==orig['prompt']
        assert q['unique']==(cn[norm(orig['prompt'])]==1)
        assert q['any_exposure']==(orig['prompt']in known)
        H=orig['chosen'][-1]['content'];F=orig['rejected'][-1]['content']
        assert q['empty_H']==(not H.strip())and q['empty_R']==(not F.strip())
        score=max(k for k in a0[i]['scores']if k is not None)
        pre=calculate(a0[i],H,F,score);post=calculate(a1[i],H,F,score)
        assert q['before']==pre and q['after']==post and q['change']=={k:post[k]-pre[k]for k in pre}
        checked+=14;count+=int(not q['assigned']and q['any_exposure'])
    assert count==s['rounds'][j]['aligned']
    rr={}
    for layer,items in [('primary',rows[j]),('unique',[v for v in rows[j]if v['unique']])]:
        top=s['rounds'][j][layer]
        rr[layer]=recalc(top['exchangeable'],items)
        for key,z in [('full',items),('used',[v for v in items if v['assigned']]),('tail',[v for v in items if not v['assigned']])]:
            st=top[key]
            assert st['prompts']==len(z)and st['slots']==7*len(z)
            for m,v in st['measures'].items():
                d=[u['change'][m]for u in z]
                assert sum(t['before'][m]for t in z)==v['before'] and sum(t['after'][m]for t in z)==v['after']
                assert sum(d)==v['net'] and sum(w>0 for w in d)==v['increase']and sum(w<0 for w in d)==v['decrease']
                if 'histogram'in v:assert collections.Counter(map(str,d))==v['histogram']
    out[j]=dict(prompts=len(records),slots=checked,tail=len(records)-len(used),matched_before_step=count,exact_outcome_totals=rr)
result=dict(passed=True,rounds=out,pins=len(s['input_pins']),script=h(Path(__file__).read_bytes()),program='Newton identities, original D1 bindings, archived scores parsed twice')
b=(json.dumps(result,sort_keys=True,indent=1)+'\n').encode()
p=C/'independent-tail.json'
if not p.exists():p.write_bytes(b)
assert p.read_bytes()==b
print(result)
