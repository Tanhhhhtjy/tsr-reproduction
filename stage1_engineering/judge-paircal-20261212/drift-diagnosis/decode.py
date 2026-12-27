"""Offline audit. Read only frozen training witnesses. No imports of inference code."""
import hashlib,json,math,re,sys
from pathlib import Path
import numpy as np
from tokenizers import Tokenizer
D=Path(__file__).resolve().parent
P=D.parent
R=P/'run'; V=R/'verification'; S=R/'stages'
def read(f):return json.loads(f.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def file(f):return sha(f.read_bytes())
def save(f,v):
    assert Path(f).name==f
    (D/f).write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
pin='f9553d964a0fe9988b91182672d3802cb13883c1020c24e9d25fe108a6012cd7'
assert __debug__ and file(P/'protocol.json')==pin and read(P/'summary.json')['status']=='STOP_D0_ZERO_FIT'
assert file(V/'final-stop.json')==read(P/'summary.json')['independent_sha256']
stop=read(V/'final-stop.json')
paths={(s,k):(rd,lg) for s,k,rd,lg in stop['bindings']}
loc=read(S/'eligibility/locations.json')
schedule=read(S/'eligibility/plan.json')
idx=read(R/'inputs/drift_online/index.json')
fixed=read(S/'drift/original-prefix.json')
edits={x['key']:x for x in stop['measurements']}
drift={x['id']+'/'+x['order']:x for x in read(V/'drift.json')['records']}
assert set(edits)==set(idx)==set(fixed)==set(drift) and len(drift)==64
tk=P.parent/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'
t=Tokenizer.from_file(str(tk)); th=file(tk)
def dec(x):return t.decode(x,skip_special_tokens=False)
def inputs(k):
    q=idx[k]; f=R/'inputs/drift_online'/q['data']
    assert file(f)==q['sha'] and q==loc[k]['ref']
    with np.load(f,allow_pickle=False) as rec: x,m=rec['x'],rec['m']
    assert q['layout']==sha(x.astype('<i4').tobytes()+bytes(m)+np.arange(len(x),dtype='<i4').tobytes())
    body=dec(x[m==1].tolist())
    def get(field):
        return json.JSONDecoder().raw_decode(body.split('\n'+field+': ',1)[1])[0]
    return [get(z) for z in ['Question','Response A','Response B']]
def readout(k,stage):
    folder=R/'raw'/stage/sha(k.encode())
    p=folder/'receipt.json'; raw=(folder/'logits.safetensors').read_bytes()
    o=read(p); r=o['packed']['data']; b=r['binding']; ids=r['ids']
    assert paths[stage,k]==(file(p),sha(raw)) and sha(raw)==o['logits_sha']
    assert o['key']==k==b['pair']+'/'+b['order'] and b['physical_sha']==idx[k]['layout'] and b['protocol']==pin and b['tokenizer']==th
    n=int.from_bytes(raw[:8],'little')
    info=json.loads(raw[8:n+8])['logits']
    assert info['dtype']=='BF16' and info['shape']==[2,152064]
    v=(np.frombuffer(raw,'<u2',offset=n+8).astype('<u4')<<16).view('<f4').reshape(2,-1)[:,15:21].astype('float64')
    e=np.exp((v-v.max(axis=1,keepdims=True))/3)
    u=((e@np.arange(6))/e.sum(axis=1)).tolist()
    assert all(abs(r['values'][j]['u3']-a)<1e-10 for j,a in enumerate(u))
    assert ids[-1] in (151643,151645)
    text=dec(ids[:-1]); marks=list(re.finditer(r'(?<!\w)Score ([AB]):[ \t]*([0-5])(?=$|\s|[.,;:!?)](?!\d))',text))
    assert [m[1] for m in marks]==['A','B']
    for i,mark in zip(r['coords']['at'],marks,strict=True):
        assert ids[i]==15+int(mark[2]) and dec(ids[:i])==text[:mark.start(2)]
    before=text[:marks[0].start()]
    end=next(i for i in reversed(range(r['coords']['at'][0])) if before.startswith(dec(ids[:i])))
    assert end==r['coords']['body']
    body=dec(ids[:end])
    assert body.strip()==before.strip()
    return ids[:end],dict(text=body,length=end,score=[int(m[2]) for m in marks],u=u,
        receipt=str(p.relative_to(P)),receipt_sha=file(p),score_file_sha=sha(raw))
def distance(x,y):
    # Myers bit-vector Levenshtein, integer token equality.
    if not x:return len(y)
    b={}
    for i,k in enumerate(x):b[k]=b.get(k,0)|(1<<i)
    pv=~0;mv=0;d=len(x);last=1<<(len(x)-1)
    for k in y:
        eq=b.get(k,0); xv=eq|mv; xh=(((eq&pv)+pv)^pv)|eq
        ph=mv|~(xh|pv); mh=pv&xh
        d+=int(bool(ph&last))-int(bool(mh&last))
        ph=ph<<1|1; mh=mh<<1;pv=mh|~(xv|ph);mv=ph&xv
    return d
def raw():
    results=[]
    for kind in ['program','human']:
        for i,key in enumerate(schedule['drift'][kind],1):
            stem=('P' if kind=='program' else 'H')+('%02d'%i)
            ab=inputs(key+'/AB');ba=inputs(key+'/BA')
            assert ba==[ab[0],ab[2],ab[1]]
            for j,order in enumerate(['AB','BA']):
                k=key+'/'+order
                r=drift[k]
                x,old=readout(k,loc[k]['bank']); y,new=readout(k,'drift_online')
                d=distance(x,y); den=max(1,len(x),len(y))
                assert (d,den)==(edits[k]['distance'],edits[k]['denominator'])
                assert abs(d/den-r['edit'])<1e-15 and fixed[k]==r['fixed']
                for os,v in [('before',old),('after',new)]:
                    assert sha(v['text'].encode())==r[os]['body'] and v['score']==r[os]['digits']
                w=r['winner']^j
                results.append(dict(case=stem+'/'+order,key=k,kind=kind,order=order,pair=stem,style=r.get('style','human'),gold=r.get('gold'),foil=r.get('foil'),
                    target='AB'[w],before=old,online=new,fixed=[z['u3'] for z in fixed[k]],d=d,den=den,ratio=d/den,large=2*d>den))
    return results
if __name__=='__main__':
    for row in raw():
        case=row['case']
        if any(case.startswith(s) for s in sys.argv[1:]):
            if case.endswith('AB'):
                q,a,b=inputs(row['key']);print('\n'+case[:3],row['gold'],row['target'],q[:290],'\n',a[:170],'\n',b[:170])
            print(case,row['before']['text'].strip(),'\n→',row['online']['text'].strip())

