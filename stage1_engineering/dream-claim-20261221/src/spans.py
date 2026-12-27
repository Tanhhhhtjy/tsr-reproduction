"""Build a finite verbatim copying language per task with no label or external text."""
from pathlib import Path
import sys,io,os,re,json,hashlib,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from tokenizers import Tokenizer
import numpy as np
Z=24
def columns(t,q,a):
    texts=[a,q]
    paths=[];widths=[]
    for domain,s in enumerate(texts):
        enc=t.encode(s,add_special_tokens=False)
        assert t.decode(enc.ids,skip_special_tokens=False)==s
        ok=enc.offsets
        charpos={}
        for i,(u,v) in enumerate(ok):
            for off in range(u,v):charpos.setdefault(off,[i,i])[1]=i
        words=list(re.finditer(r'\w+',s,re.UNICODE))
        for j,u in enumerate(words):
            l=u.start();t0=charpos[l][0]
            for v in words[j:]:
                r=v.end();t1=charpos[r-1][1]+1
                if t1-t0>Z:break
                phrase=s[l:r]
                if '\n' in phrase or '\r' in phrase or '"' in phrase:break
                if s.find(phrase)!=l or s.rfind(phrase)!=l or phrase in texts[1-domain]:continue
                paths.append(phrase);widths.append([domain,l,r,t0,t1])
    # One batch call for all admissible original word intervals.
    ids=t.encode_batch(paths,add_special_tokens=False)
    result=[]
    for x,s,z in zip(ids,paths,widths,strict=True):
        v=x.ids
        if not 1<=len(v)<=Z:continue
        assert 1 not in v and 0<=min(v) and max(v)<128000
        result.append(z+[len(v)]+v+[-1]*(Z-len(v)))
    assert result
    return np.array(result,dtype=np.int32)
def signature(a):return digest(a.astype('<i4',copy=False).tobytes())
def filepath(arm,i):return R/'inputs/spans'/arm/(str(i).zfill(3)+'.npz')
def load_spans(arm,j,k):
    p=filepath(arm,j)
    with np.load(p,allow_pickle=False) as f:x=f['data']
    assert signature(x)==k['hash'] and list(x.shape)==[k['n'],30] and x.dtype==np.int32
    return x
def build():
    t=Tokenizer.from_file(str(M/'tokenizer.json'))
    totals={};manifest={}
    for arm in A:
        docs=read(R/'inputs'/(arm+'.json'));records=[];begin=time.time()
        for j,row in enumerate(docs):
            p=filepath(arm,j);p.parent.mkdir(exist_ok=True,parents=True)
            if p.exists():
                with np.load(p,allow_pickle=False) as f:d=f['data']
            else:
                d=columns(t,row['q'],row['a'])
                w=p.with_suffix('.work')
                with w.open('xb') as f:np.savez_compressed(f,data=d)
                w.replace(p)
            records.append(dict(id=row['id'],hash=signature(d),n=len(d),answer=int((d[:,0]==0).sum()),archive=hfile(p)))
            if (j+1)%40==0:print('indexed',arm,j+1,len(docs),int(time.time()-begin),flush=True)
        totals[arm]=dict(rows=len(records),entries=sum(r['n'] for r in records),smallest=min(r['n'] for r in records),empty_answer=sum(not r['answer'] for r in records))
        manifest[arm]=records
    write(R/'inputs/index.json',manifest)
    write(R/'checks/copy.json',dict(counts=totals,code=hfile(Path(__file__)),index=hfile(R/'inputs/index.json')))
    print(totals)
if __name__=='__main__':build()
