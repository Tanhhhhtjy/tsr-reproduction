import gzip,json,re,subprocess,struct,unicodedata
from collections import Counter
from spec import *
def norm(s):return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
def views(q,f):
    if f=='json':keys=[q,q.split('acceptance schema is\n')[-1]]
    elif 'Reference: ' in q:keys=[q,q.split('Reference: ',1)[1]]
    elif f=='arithmetic':keys=[q,q[q.index('Please '):]]
    else:keys=[q,q[q.index('production request: ')+len('production request: '):].split('. A short acknowledgement')[0]]
    return list(dict.fromkeys(map(norm,keys)))
def read_rows(name):
    with (OUT/'raw'/f'{name}.jsonl').open() as f:return list(map(json.loads,f))
def join(tag,X,Y):
    base=OUT/'withheld';p=base/(tag+'.bin');dest=OUT/'checks'/(tag+'-edges.txt')
    docs=[(q,False,ids) for q,ids in X.items()]+[(q,True,ids) for q,ids in Y.items()]
    with p.open('wb') as f:
        for q,active,_ in docs:
            b=q.encode();f.write(struct.pack('<BI',int(active),len(b))+b)
    r=subprocess.run([OUT/'src/near_cross',p,dest],capture_output=True,text=True,check=True)
    p.unlink()
    exact=set(X)&set(Y);edges=[]
    with dest.open() as f:
        for ln in f:
            a,b,n,d=map(int,ln.split());edges.append(dict(left=docs[a][2],right=docs[b][2],texts_sha256=[digest(docs[a][0]),digest(docs[b][0])],inter=n,union=d))
    return dict(distinct_views=[len(X),len(Y)],exact=len(exact),near=len(edges),edges=edges,native_receipt=r.stderr.strip(),edges_file_sha256=filehash(dest))
def main():
    train=read_rows('train');hold=read_rows('holdout')
    registry=OUT.parent/'stage0/withheld/protected.jsonl.gz';proof=json.loads((OUT.parent/'stage0/checks/protection-sources.json').read_text())
    assert filehash(registry)==proof['protected_sha256']
    with gzip.open(registry,'rt') as f:bank=dict(map(json.loads,f))
    def index(rows):
        z={}
        for r in rows:
            for q in views(r['prompt'],r['family']):z.setdefault(q,[]).append(r['id'])
        return z
    a,b=index(train),index(hold);combined={**a,**b}
    results={k:v for k,v in [('held_vs_train',join('held-vs-train',a,b)),('vs_protected',join('vs-protected',bank,combined))]}
    aset=lambda rows:{norm(v) for r in rows for v in r['answers']}
    overlap=len(aset(train)&aset(hold))
    write('checks/decontamination.json',dict(passed=all(d['near']==0 for d in results.values()) and overlap==0,
        cross_split_candidate_text_exact=overlap,normalization='NFKC casefold whitespace; full and operative views',method='exact Unicode char-5 Jaccard >=4/5',protected_hash=filehash(registry),sources=proof['labels'],scope=results))
if __name__=='__main__':main()
