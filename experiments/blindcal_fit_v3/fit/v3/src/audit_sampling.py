"""Read sealed raw logit bytes, not the sampler's text or scores. One CPU thread, no I/O to held panels."""
import sys,random,math,itertools,re,hashlib,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import numpy as np
import jobs,truth,layout
N='neighbors'
def logits(f,digest,n):
    w=f.read_bytes()
    assert sha(w)==digest
    m=struct.unpack('<Q',w[:8])[0];info=json.loads(w[8:8+m])['logits']
    assert info==dict(dtype='BF16',shape=[n,152064],data_offsets=[0,n*304128])
    assert len(w)==8+m+n*304128
    return np.frombuffer(w,offset=8+m,dtype='<u2').reshape(n,152064)
def restore(t):return np.left_shift(t.astype(np.uint32),16).view('<f4')
def replay(stage,visit,deep=True):
    rel=RUN/'inputs'/stage
    manifest=read(rel/'manifest.json')
    path=RUN/'seals'/(stage+'.json')
    index=read(path)
    assert hashfile(rel/'manifest.json')==index['manifest']
    seen={};nbytes=ntok=0
    for gid,job in manifest['batches'].items():
        gp=RUN/'raw'/stage/gid
        receipt=check_frozen(gp/'receipt.json',index['batches'][gid])
        inputs=check_frozen(rel/(gid+'.json'),job['sha'])
        assert receipt['input']==job['sha']and job['keys']==[k for k,t in inputs['items']]
        assert receipt['uuid']==UIDS[receipt['rank']] and receipt['lease']
        assert receipt['n']==job['n']==len(receipt['rows'])
        for k,item in inputs['items']:
            row=receipt['rows'][k];n=len(row['ids'])
            assert index['rows'][k]==dict(group=gid,row=row)
            assert item['sha']==row['layout']==sha(np.asarray(item['ids'],dtype='<i4').tobytes()+bytes(item['mask'])+np.arange(len(item['ids']),dtype='<i4').tobytes())
            assert row['physical']==len(item['ids'])and row['attended']==sum(item['mask'])
            assert item['seed']==row['seed']and row['temperature']==int(stage==N)
            assert not set(row['ids'][:-1])&set(END) and (row['ids'][-1]in END)==(row['stop']=='EOS') and 0<n<=row['cap']
            assert n==row['cap'] or row['stop']=='EOS'
            assert k not in seen
            f=gp/(k+'.safetensors');mat=logits(f,row['logits_sha256'],n)
            if stage==N:
                rng=random.Random(item['seed'])
                assert item['seed'] is not None
                for j,winner in enumerate(row['ids']):
                    z=restore(mat[j]).astype('float64')
                    assert np.isfinite(z).all()
                    c=np.exp(z-z.max()).cumsum()
                    val=rng.random()*c[-1]
                    assert (winner==0 or c[winner-1]<=val) and val<c[winner]
            elif deep:
                for n0 in range(0,n,12):
                    x=restore(mat[n0:n0+12])
                    assert np.isfinite(x).all()and x.argmax(-1).tolist()==row['ids'][n0:n0+12]
            seen[k]=visit(k,item,row,mat)
            ntok+=n;nbytes+=mat.nbytes
    assert set(seen)==set(index['rows']) and len(seen)==manifest['count']
    return seen,dict(stage=stage,batches=len(manifest['batches']),requests=len(seen),tokens=ntok,bytes=nbytes,seal=hashfile(path),all_rows=deep)
def verify_near():
    prereq()
    ui=jobs.interface()
    raw,stats=replay(N,lambda k,x,y,m:y)
    parents=read(HROOT/'near-index.json');pv=read(HROOT/'program.json')
    assert len(parents)==288 and len(set(sum(parents.values(),[])))==len(raw)==1152
    group={f:t for fs,t in [('studio courier gallery balance crates column','number'),('both band priority unless_mutex','logic'),('schema consensus','record')]for f in fs.split()}
    evidence={};available={};pairs={}
    for parent,keys in parents.items():
        t=truth.parse(pv[parent]['question'])
        assert t['value']==pv[parent]['gold']
        valid={}
        for k in keys:
            row=raw[k];r=row['ids']
            if r[-1]not in END or set(r[:-1])&ui.special:continue
            text=ui.decode(r[:-1])
            if len(text)>120 or not text.isascii():continue
            z=re.fullmatch(r'([ \t]*(?:(?:The answer is|My answer is|Answer:|Final answer:) )?)([A-Za-z]+|0|[1-9][0-9]{0,8})(\.?[ \t]*\n?)',text)
            if not z:continue
            val=z[2]
            if 'branch'in t:
                if val not in [t['first'],t['second']]:continue
            elif not val.isdigit():continue
            valid[k]=(val==t['value'],(z[1],z[3]),len(text),len(r)-1,text,val)
        combos=[]
        for i,j in itertools.combinations(keys,2):
            if i not in valid or j not in valid:continue
            a,b=valid[i],valid[j]
            if a[0]==b[0]or a[1]!=b[1]or any(5*min(a[z],b[z])<4*max(a[z],b[z])for z in (2,3)):continue
            combos.append((abs(a[2]-b[2]),abs(a[3]-b[3]),stable('neighbor-choice',parent,i,j),i,j))
        evidence[parent]=dict(legal=len(valid),true=sum(z[0]for z in valid.values()),pairs=len(combos))
        if combos:
            _,_,_,i,j=min(combos);a,b=valid[i],valid[j]
            available[parent]=('equal'if a[2]==b[2]else 'long'if (a[2]>b[2])==a[0]else 'short')
            pairs[parent]=set([i,j])
    keep=read(COLD/'near-kept.json');stats0=read(RUN/'supply.json')
    cap=Counter(available.values())
    n_eq=min(72,cap['equal']);tot=n_eq+2*min(cap['long'],cap['short'],(72-n_eq)//2)
    assert tot==len(keep)and len(available)==stats0['n_prior_to_matching']
    assert all(set(z['response_keys'])==pairs[z['parent_view']]and longwin(z)==available[z['parent_view']]for z in keep.values())
    types=Counter(group[t['family']]for t in keep.values())
    decision=16<=tot<=72 and len(types)==3
    assert stats0['pass_supply']==decision and set(stats0['per_view'])==set(evidence)
    for k,a in evidence.items():
        b=stats0['per_view'][k]
        assert (a['legal'],a['true'],a['pairs'])==(b['parsed'],b['true'],b['options'])
    write(COLD/'independent-near.json',evidence)
    stats.update(available=len(available),before_balance=cap,kept=tot,classes=types,valid=decision,digest=hashfile(Path(__file__)),candidate_counts=Counter(x['true']for x in evidence.values()),parsed=sum(x['legal']for x in evidence.values()),possible=sum(x['pairs']for x in evidence.values()))
    write(RUN/'independent-near.json',stats);print(compact(stats))
if __name__=='__main__':verify_near()
