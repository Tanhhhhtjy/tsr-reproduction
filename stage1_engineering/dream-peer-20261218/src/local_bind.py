"""Locate a focal claim by reference to *old* notes. No probability scores in this step."""
import sys,re,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mark import G,T,E,R,A,d,read,save,pin,seen,h,P,Counter
def pairs():
    pin(A/'LOCAL_PLAN.md');pin(Path(__file__).resolve())
    cases=read(R/'checks/contrast.json')['records']
    old=read(T/'private/initial.json');new=read(G/'private/new.json')
    slots=read(G/'checks/slots.json')
    joint={x['q']:x for x in read(R/'checks/joined.json') if x['arm']=='old_h'}
    raw={x['q']:x for x in read(R/'checks/feasibility.json')['manifest']}
    focus={}
    for c in cases:
        if c['negative']!='FF':continue
        u=c['q'];i=joint[u]['root'];z=raw[u]
        assert h(old[i]['q'])==u and z['type']==c['group'] and not z['training_overlap'] and not z['compared_prior']
        r={}
        for k,g in zip(('prior','rival'),z['type']):
            key=z[k]
            x=next(v for v in joint[u]['top'] if v['hash']==key)
            v=next(s for s in slots[i]['H'] if s['reason']=='eligible' and s['slot']==x['slot'])
            assert x['grade']==g and v['score']==5 and v['answer']==key
            a=old[i][v['prior_key']] if v['prior_key'] else new[i][key]['answer']
            assert h(a)==key
            r[g]=a
        focus[c['seq']]=(i,u,r['N'],r['Y'])
    assert len(focus)==43
    return focus
def snip(s,pat,span):
    out=[]
    for m in re.finditer(pat,s,re.I):
        l=max(0,m.start()-span);r=min(len(s),m.end()+span)
        if out and l<=out[-1][1]+5:out[-1][1]=r
        else:out.append([l,r])
    return ' … '.join(str(l)+': '+s[l:r].replace('\n',' ') for l,r in out)
def bind():
    from tokenizers import Tokenizer
    book=pairs()
    hist=d('history-read')
    tokpath=E/'judge-stage1-20261119/rebuild/run/models/M1/tokenizer.json'
    token=Tokenizer.from_str(pin(tokpath).decode())
    spec=read(hist/'inputs/layouts.json');metadata=read(hist/'inputs/mapping.json')
    terms={}
    for line in pin(R/'checks/local-keys.txt').decode().splitlines():
        if not line:continue
        j,v,num,pat=line.split(' ',3)
        assert v in 'DSTU' and int(j) not in terms
        terms[int(j)]=(v,int(num),pat)
    assert set(terms)==set(book)
    out=[]
    for j,(i,q,n,y) in book.items():
        pos,num,pat=terms[j];v=metadata[i];assert v['prompt']==q and not v['early_match']
        z=dict(seq=j,root=i,q=q,prior='N' if v['selectedH']==h(n) else 'Y',stance=pos,
               prompt_trim=v['pre_tokens']>512,focus=None)
        assert h(n if z['prior']=='N' else y)==v['selectedH']
        for g,t in (('N',n),('Y',y)):
            a=next(r for r in spec[i]['candidates'] if r['answer']==h(t));s=a['suffix']
            assert len(s)==a['untrimmed'] and s[-3:]==[128001,198,128001]
            tt=token.encode(t,add_special_tokens=False);seq=tt.ids
            offset=len(s)-len(seq)-3
            assert s[offset:-3]==seq and offset>0 and token.decode(seq,skip_special_tokens=False)==t
            if g=='N' and num:
                hits=list(re.finditer(pat,t,re.I));assert len(hits)>=num,(j,len(hits))
                m=hits[num-1];point=(m.start()+m.end()-1)//2
                idx=next(k for k,(l,r) in enumerate(tt.offsets) if l<=point<r)
                z['focus']=dict(char=[m.start(),m.end()],word=h(m.group()),token=idx,tid=seq[idx])
            z[g]=dict(answer=h(t),n=len(seq),chars=len(t),offset=offset)
        out.append(z)
    digest=save('checks/local-bound.json',dict(events=out,pins=seen))
    print(len(out),sum(x['focus'] is not None for x in out),Counter(x['stance'] for x in out),Counter(x['N']['offset'] for x in out),sum(x['prompt_trim'] for x in out),digest)
if __name__=='__main__':
    if sys.argv[1]=='bind':bind()
    else:
        z=pairs()
        for line in sys.stdin:
            if not line.strip():continue
            j,terms=line.strip().split(' ',1);i,q,n,y=z[int(j)]
            print(j)
            for g,b in [('n',n),('y',y)]:
                if sys.argv[1]=='full':
                    if g in terms:print(g,b)
                else:print(g,snip(b,terms,int(sys.argv[1])) or '—')

