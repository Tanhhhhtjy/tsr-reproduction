"""Independent check on hashes. No imports of replay, policy, or production code."""
import json,hashlib,sys,os,collections
from pathlib import Path
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
r=Path(__file__).resolve().parents[1]
d=r/'checks'
def load(k):return json.loads((d/(k+'.json')).read_bytes())
def hashfile(f):
    a=hashlib.sha256()
    with f.open('rb') as g:
        for chunk in iter(lambda:g.read(1024*1024),b''):a.update(chunk)
    return a.hexdigest()
def cert(C,P,F,v):
    out={}
    def scored(x,indices,priority):
        return [(x[j][0],priority,j) for j in indices if x[j][0] is not None]
    lc=scored(C,range(7),0)
    lp=scored(P,range(7),1)
    high=scored(C,range(7),1)+scored(F,v,0)
    small=lc+lp
    if not high or not small:return {'reason':'no_valid_score_candidates'}
    hi,hpos,_=min(high,key=lambda t:(-t[0],t[1],t[2]))
    lo,lpos,_=min(small)
    if lo>=hi:return {'reason':'nonpositive_score_gap'}
    allowed=[]
    for z,source,j in high:
        if (z,source)!=(hi,hpos):continue
        ch=[F,C][hpos][j]
        for y,a,k in small:
            if (y,a)!=(lo,lpos):continue
            re=[C,P][lpos][k]
            if re[2]!=ch[2]:allowed.append((j,k,ch,re))
    if not allowed:return {'reason':'no_distinct_text_pair'}
    possible=[p for p in allowed if p[2][3]<=2500]
    if not possible:return {'reason':'no_chosen_within_character_limit'}
    j,k,u,w=min(possible)
    return dict(H=u[1],R=w[1],h=u[3],r=w[3],hi=hi,lo=lo,s=['Mi','M0'][lpos],pos=['Mf','Mi'][hpos],d=u[3]-w[3])
def mask(x,k):
    return [a if j<k else [None,None,None,None] for j,a in enumerate(x)]
def run():
    target=load('replay')
    toks=load('tokens')
    bound={**target['inputs'],**toks['input_sha256']}
    for f,v in bound.items():assert hashfile(r.parents[1]/f)==v,f
    q=load('rows')
    xyz=load('candidates')
    previous=json.loads((r.parent/'dream-bridge-20261221/checks/cross-rows.json').read_bytes())
    n=len(q)
    assert len(previous)==len(xyz)==n==5000
    masks=collections.Counter()
    errors=collections.Counter()
    zeros=collections.Counter()
    for i,(u,a,b) in enumerate(zip(q,xyz,previous,strict=True)):
        C,P,F=[a[k] for k in 'CPF']
        assert u['i']==b['i']==i
        assert all(len(t)==7 and all(x[0] is None or 0<=x[0]<=5 for x in t) for t in (C,P,F))
        assert any(c[0] is not None for c in C)
        s=u['states']
        assert b['D1']==s[u['P'][7]]==s[u['F'][0]] and s[u['F'][7]]==b['D2']
        for j in range(8):
            assert s[u['P'][j]]==cert(C,mask(P,j),F,[])
            assert s[u['F'][j]]==cert(C,P,F,range(j))
        z=next((j+1 for j in range(7) if len({p[2] for p in P[:j+1] if p[0]==0})>=2),7)
        if any(c[0]==0 for c in C):z=0
        # Both first floor representatives suffice even against a future exact-text collision.
        low,side=min((w[0],a) for a,x in enumerate([C,P[:z]]) for w in x if w[0] is not None)
        negative={p[2] for p in [C,P[:z]][side] if p[0]==low}
        accepts=[j for j,(_,_,k,nchar) in enumerate(F) if nchar<=2500 and len(negative-{k})]
        first5=min((j for j,x in enumerate(F) if x[0]==5),default=6)
        wins=[j for j in accepts if F[j][0]==5]
        stop=0 if low==5 else min(wins)+1 if wins else 7
        increments=[0,1,2,4,7]
        ceiling=lambda j:min(k for k in increments if k>=j)
        assert s[u['wrong'][0]]==s[u['F'][first5+1]]
        assert s[u['wrong'][1]]==cert(C,P,F,accepts)
        for j,a in enumerate(u['wrong']):
            if a!=u['F'][7]:errors[str(j)]+=1
        for mode,g in u['paths'].items():
            need=list(range(stop))
            if mode=='waves':need=list(range(ceiling(stop)))
            if mode=='eligible' and low<5:
                need=[j for j in accepts if j<stop]
                if not wins:need.extend(sorted(set(range(7))-set(need)))
            assert need==g['F'] and g['P']==(ceiling(z) if mode=='waves' else z)
            assert (not need)==(low==5)
            assert cert(C,mask(P,g['P']),F,need)==b['D2'] and cert(C,mask(P,g['P']),F,[])==b['D1']
            zeros[mode]+=int(len(need)==0)
            masks[mode+'_P']+=g['P'];masks[mode+'_F']+=len(need)
    assert all(a==target['train_sha'] for a in target['actual_sha'].values())
    v=dict(status='MATCH',rows=n,reference_digests=target['train_sha'],edge_or_final_state_comparisons=2*8*n,
        checked_stops=len(zeros)*n,negative_disagreements=dict(errors),calls=dict(masks),zero_future=dict(zeros),
        pinned_inputs=len(bound),method='Ordering from independent (score, priority, index) tuples on stripped and nonstripped SHA-256 keys')
    f=d/'independent.json'
    raw=(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
    if not f.exists():
        with f.open('xb') as g:g.write(raw)
    assert f.read_bytes()==raw
    print(json.dumps(v))
if __name__=='__main__':run()
