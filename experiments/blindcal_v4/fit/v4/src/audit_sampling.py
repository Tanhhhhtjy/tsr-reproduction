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
