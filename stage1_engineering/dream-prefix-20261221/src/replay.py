"""Re-use prior full tables; test the two coupled selectors without writing any prompts or responses."""
from pathlib import Path
import sys,ast,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from policy import decide,floor
pin_source()
from length_pairing import select_first_distinct_pair
from score_validation import extract_score
SYS=next(ast.literal_eval(x.value) for x in ast.parse((S/'build_pairs.py').read_text()).body if isinstance(x,ast.Assign) and getattr(x.targets[0],'id','')=='SYS')
modes=['serial','waves','eligible']
tables=['D1','D2']
paths=['data/iter1/D1','data/iter1_future_tie_charcap_distinct/D2']
sha={m:[hashlib.sha256() for _ in tables] for m in modes}
want=[]
for path,n in zip(paths,[3965,3903]):
    b=raw(path+'/train.json')
    assert len(b.splitlines())==n
    want.append(h(b))
    st=json.loads(raw(path+'/stats.json'))
    assert st['n_pairs']==n and st['n_prompts']==5000 and st['drop_invalid_scores'] and st['strict_score_gap']
    assert st['max_chosen_characters']==2500 and st['pair_selection']=='future_tie_charcap_distinct' and st['rejected_tie_break']=='current'
def line(q,match):
    if not match['valid']:return b''
    def chat(t):return [SYS,dict(content=q,role='user'),dict(content=t,role='assistant')]
    obj=dict(prompt=q,chosen=chat(match['chosen']['text']),rejected=chat(match['rejected']['text']))
    return (json.dumps(obj,ensure_ascii=False)+'\n').encode()
def pack(m):
    if not m['valid']:return dict(reason=m['reason'])
    u,v=m['chosen'],m['rejected']
    a,b=u['text'],v['text']
    return dict(H=h(a),R=h(b),h=len(a),r=len(b),hi=u['score'],lo=v['score'],s=v['source'],pos=u['source'],d=len(a)-len(b))
def filter_at(t,idx):
    ix=[j for j in sorted(idx) if t['scores'][j] is not None]
    return dict(scores=[t['scores'][j] for j in ix],responses=[t['responses'][j] for j in ix])
def execute():
    old=ref()
    digestrows=[];receipt=[];missing=collections.Counter()
    for i,(o,c,p,f) in enumerate(zip(old,*map(archive,'CPF'),strict=True)):
        q=c['prompt']
        assert o['i']==i and p['prompt']==q==f['prompt']
        x={}
        for side,w in zip('CPF',(c,p,f)):
            assert all(len(w[k])==7 for k in ('responses','scores','score_errors','judgments'))
            bucket=[]
            for j,(t,s,err,ev) in enumerate(zip(w['responses'],w['scores'],w['score_errors'],w['judgments'],strict=True)):
                assert extract_score(ev)==(s,err)
                if s is None:missing[side]+=1
                bucket.append([s,h(t),h(t.strip()),len(t)])
            x[side]=bucket
        digestrows.append(x)
        current=filter_at(c,range(7))
        def solve(pk,fids=None):
            return select_first_distinct_pair(current,filter_at(p,range(pk)),None if fids is None else filter_at(f,fids),max_chosen_characters=2500)
        def low(x):return [(s,k) for s,_,k,l in x]
        c0,p0=low(x['C']),low(x['P'])
        routes={}
        for mode in modes:
            qp=[];qf=[]
            def getp(j):
                qp.append(j)
                return p0[j]
            def getf(j):
                qf.append(j)
                return x['F'][j][0]
            def inspect(j):
                return x['F'][j][2:]
            g=decide(c0,7,7,getp,inspect,getf,mode)
            assert qp==list(range(g['P'])) and qf==g['F'] and len(qf)==len(set(qf))
            for stage,out in enumerate((solve(g['P']),solve(g['P'],g['F']))):
                assert pack(out)==o[tables[stage]],(i,mode,stage)
                sha[mode][stage].update(line(q,out))
            routes[mode]=g
        # Independently replay prefix curves. The old full endpoints and past-free endpoint are pinned.
        variants=[o['D1_no_past']]+[pack(solve(j)) for j in range(1,7)]+[o['D1']]
        future=[o['D1']]+[pack(solve(7,range(j))) for j in range(1,7)]+[o['D2']]
        ceiling=next((j+1 for j,a in enumerate(x['F']) if a[0]==5),7)
        _,lows=floor(c0,p0)
        allowed=[j for j,(_,_,key,n) in enumerate(x['F']) if n<=2500 and any(z!=key for z in lows)]
        naive=[future[ceiling],pack(solve(7,allowed))]
        # Reuse per-row result codes to avoid storing any extra text.
        states=[]
        def code(d):
            if d not in states:states.append(d)
            return states.index(d)
        rec=dict(i=i,paths=routes,P=[code(v) for v in variants],F=[code(v) for v in future],
                 wrong=[code(v) for v in naive],states=states)
        receipt.append(rec)
    assert len(receipt)==5000
    actual={k:[u.hexdigest() for u in v] for k,v in sha.items()}
    assert all(a==want for a in actual.values())
    save('candidates',digestrows,True)
    save('rows',receipt,True)
    evidence=dict(inputs=pins,rows=len(old),tables=tables,invalid=dict(missing),actual_sha=actual,train_sha=want,
                  slot_fields=['score_or_null','text_sha256','stripped_sha256','characters'],negative_controls=['stop_first_five','prefilter'])
    save('replay',evidence)
    print(json.dumps({k:evidence[k] for k in ('rows','invalid','train_sha','actual_sha')}))
if __name__=='__main__':execute()
