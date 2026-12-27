"""Independent, CPU-only verification. No model code and no imports from the experimental package."""
from pathlib import Path
import os, math, json, sys, hashlib, datetime, collections, itertools
import numpy as np
from scipy.special import softmax
from scipy.stats import binomtest
from tokenizers import Tokenizer

assert not os.environ.get("CUDA_VISIBLE_DEVICES") and sys.flags.isolated and __debug__
R=Path(__file__).resolve().parents[1]
E=R.parent
P=E.parent
A=P/'analysis'/R.name
C=E/'dream-peer-20261218/checks'
def file(p):return R/Path(p)
def data(p):return json.loads(file(p).read_bytes())
def sha(v):return hashlib.sha256(v.encode('utf-8') if isinstance(v,str) else v).hexdigest()
def h(p):
    z=hashlib.sha256()
    with file(p).open('rb') as f:
        while c:=f.read(2**20):z.update(c)
    return z.hexdigest()
def close(a,b):assert math.isclose(a,b,abs_tol=2e-13,rel_tol=3e-12),(a,b)
def keep(obj,p='checks/independent.json'):
    b=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if not file(p).exists():file(p).write_bytes(b)
    assert file(p).read_bytes()==b,p
    print('checked',p,h(p))
def binding():
    p=data('protocol.json')
    assert h('protocol.json')==data('freeze.json')['sha256']=='2a69d17a5868317c5ed44326eff46d63c864060337755b96294c79c254d9f3d9'
    assert p['state']=='FROZEN' and h(A/'DECISION.md')==p['plan']
    assert h(P/'analysis/dream-peer-20261218/NEXT.md')==p['next']
    assert p['fixture_key']==h('private/control-key.json')
    for root,table in [(R,p['code_and_inputs']),(P,p['analysis_only']),(P,data('checks/binding.json')['links'])]:
        for path,pin in table.items():assert h(root/path)==pin,path
    assert data('inputs/design.json')==p['design']
    assert p['batch']==8 and p['n']=={'instrument':32,'development':248}
    assert p['design']['codes']=={'Y':[9642,7566,9891,10035,14331,14410],'N':[2822,2360,2201,912,9173,5782]}
    return p
def ledger():
    rec=data('raw/read.json')
    book=data('resource-ledger.json')
    leases=sorted((R/'run').glob('*-lease.json'))
    assert [data(p) for p in leases]==book['leases']
    good=[x for x in book['leases'] if x['status']=='SEALED']
    assert len(good)==1
    one=good[0]
    assert one['uuid']==rec['uuid']==one['before'][1] and not one['foreign_before']
    assert one['lease']==rec['lease'] and one['rc']==0 and one['sha256']==h('raw/read.json')
    assert one['worker_sha']==h('src/worker.py') and one['driver_sha']==h('src/drive.py')
    assert rec['protocol']==h('protocol.json') and not rec['api'] and not rec['training']
    t=sum(x['seconds'] for x in book['leases']);close(t,book['seconds']);close(t/3600,book['hours'])
    assert data('freeze.json')['at']<one['start']<one['end']
    for stage in rec['rows']:
        name=stage['stage']
        assert h('raw/'+name+'.json')==stage['receipt']==data('checks/'+name+'-seal.json')['receipt']
        m=data('raw/'+name+'.json')
        assert m['lease']==rec['lease'] and m['uuid']==rec['uuid'] and m['protocol']==rec['protocol']
        assert m['inputs']==h('inputs/'+name+'.json')
        assert one['start']<=m['at']<one['end']
    assert data('checks/witness.json')['identical'] and data('checks/witness.json')['rows']==rec['witnesses']
    assert len(rec['witnesses'])==2
    return rec,t
def load_table(arm,j,idx):
    info=idx[arm][j]
    path='inputs/spans/%s/%03d.npz'%(arm,j)
    assert h(path)==info['archive']
    with np.load(file(path),allow_pickle=False) as f:lib=f['data']
    assert lib.shape==(info['n'],30) and sha(lib.tobytes())==info['hash']
    return lib
def read_arm(arm,rec,p,idx,tok):
    x=data('inputs/'+arm+'.json')
    sealed=data('checks/'+arm+'-seal.json')
    run=data('raw/'+arm+'.json')
    rows=run['rows']
    assert len(x)==run['n']==len(rows)==len(idx[arm])==p['n'][arm]
    order=sorted(range(len(x)),key=lambda j:(len(x[j]['ids']),x[j]['id']))
    blocks=[]
    if arm=='instrument':
        blocks=[order[:2]]
        assert blocks[0]==[v['index'] for v in rec['witnesses']]
        order=order[2:]
    for b in range(0,len(order),8):blocks.append(order[b:b+8])
    assert run['blocks']==blocks
    observed={};what=collections.Counter();count=0
    des=p['design']
    for inds in blocks:
        width=max(len(x[i]['ids']) for i in inds)
        for j in inds:
            r=rows[j];y=x[j]
            assert r['index']==j and y['id']==r['id']==idx[arm][j]['id'] and y['id'] not in observed
            literal='<|system|>\n%s<|end_of_text|>\n<|user|>\n%s<|end_of_text|>\n<|assistant|>\n'%(des['system'],des['prompt'].format(q=y['q'],a=y['a']))
            assert sha(literal)==r['sha']==y['chat_hash'] and tok.encode(literal).ids==y['ids']
            assert r['batch']==width and r['left']==width-len(y['ids'])
            logpath='raw/%s-%03d.npy'%(arm,j)
            assert file(logpath).name==r['raw'] and h(logpath)==r['raw_sha']==sealed['raw_hashes'][r['id']]
            raw=np.load(file(logpath),allow_pickle=False)
            assert raw.dtype==np.uint16 and raw.shape==(1+len(r['steps']),128256) and len(raw)==r['stored_rows']
            if arm=='instrument' and j in blocks[0]:
                check=next(v for v in rec['witnesses'] if v['index']==j)
                assert sha(raw.tobytes())==check['digest'] and check['rows']==len(raw)
            count+=len(raw)
            values=np.zeros(raw.shape+(2,),dtype='<u2');values[:,:,1]=raw
            z=values.view('<f4').reshape(raw.shape)
            assert np.isfinite(z).all()
            top=int(np.argmax(z[0]));tie=(z[0]==z[0,top]).sum()>1
            if tie:top=-1
            assert r['tie_max']==tie and r['first']==top
            st=next((s for s,ids in des['codes'].items() if top in ids),'U')
            assert r['state']==st
            prob=softmax(z[0].astype(float));yes,no=[float(sum(prob[i] for i in des['codes'][s])) for s in ('Y','N')]
            for k,v in [('Z',yes+no),('q_yes',yes/(yes+no)),('mass_Y',yes),('mass_N',no)]:close(r[k],v)
            obs={'y':st,'q':yes/(yes+no),'z':yes+no,'j':j,'qhash':sha(y['q']),'a':sha(y['a']),'len':len(y['a'])}
            what['state_'+st]+=1
            if st!='Y':
                assert len(raw)==1 and not r.get('citation')
            else:
                mat=load_table(arm,j,idx)
                prefix=[]
                assert 2<=len(r['steps'])<=25 and r['steps'][-1]['picked']==1
                for k,record in enumerate(r['steps']):
                    pool=np.flatnonzero((mat[:,6:6+k]==np.array(prefix,dtype=np.int32)).all(axis=1))
                    assert len(pool)>0
                    choices=set(int(mat[ii,6+k]) if mat[ii,5]>k else 1 for ii in pool)
                    sc=z[k+1];winner=min(choices,key=lambda w:(-float(sc[w]),w))
                    assert winner==record['picked'] and len(choices)==record['n'] and int(sc.argmax())==record['greedy']
                    assert (len(choices)==1)==record['forced'] and (sc[winner]<sc.max())==record['changed']
                    what['constrained_moves']+=int(record['changed']);what['forced']+=int(record['forced'])
                    if winner==1:assert k==len(r['steps'])-1
                    else:prefix.append(winner)
                ii,=[l for l in pool if mat[l,5]==len(prefix)]
                side,a,b,l,u,span=map(int,mat[ii,:6])
                article=y['q' if side else 'a'];other=y['a' if side else 'q']
                text=tok.decode(prefix,skip_special_tokens=False)
                assert text==article[a:b] and article.find(text)==article.rfind(text)==a and text not in other
                offsets=tok.encode(article,add_special_tokens=False).offsets
                hits=[i for i,(s,e) in enumerate(offsets) if s<b and a<e]
                assert [l,u]==[min(hits),max(hits)+1] and 1<=span<=24 and 1<=u-l<=24
                quote=dict(chars=[a,b],length=len(prefix),words=[l,u],sha=sha(text),source='request' if side else 'answer',index=int(ii),original_width=u-l)
                assert quote==r['citation']
                obs['cite']=quote
                what['cite_'+quote['source']]+=1
                what['changed_at_all']+=int(any(v['changed'] for v in r['steps']))
                what['changed_initial']+=int(r['steps'][0]['changed'])
            observed[r['id']]=obs
    return observed,dict(what),count
def test_instrument(z,result):
    fixed=data('private/control-key.json')
    assert set(fixed)==set(z) and len(z)==32
    pairs=collections.defaultdict(dict)
    for k,t in fixed.items():
        v=z[k];c=v.get('cite')
        hit=bool(c and c['source']==t['source'] and t['point'] in range(*c['chars']))
        pairs[t['group'],t['k']][t['expected']]=(v['y'],hit,v['q'])
    sums={}
    for typ in {k for k,j in pairs}|{'all'}:
        s=[(p['N'],p['Y']) for (g,k),p in pairs.items() if g==typ or typ=='all']
        totals=dict(pairs=len(s),valid=sum((u[0]!='U')+(w[0]!='U') for u,w in s),
          correct_positive=sum(w[0]=='Y' for u,w in s),correct_negative=sum(u[0]=='N' for u,w in s),
          both=sum(u[0]=='N' and w[0]=='Y' for u,w in s),positive_hit=sum(w[1] for u,w in s),
          both_with_hit=sum(u[0]=='N' and w[1] for u,w in s),separations=sum(w[2]>u[2] for u,w in s))
        assert totals==(result['totals'] if typ=='all' else result['by_kind'][typ])
        sums[typ]=totals
    m=sums['all'];ok=m['valid']>=30 and m['correct_negative']>=1 and m['positive_hit']>=1
    assert ok==result['passed']==data('checks/instrument.json')['passed']
    return ok,sums


def boot_mc(choices,labels,ref,claim):
    d=[int(a==y)-int(b==y) for a,b,y in zip(choices,ref,labels,strict=True)]
    n=len(d);g=d.count(1);l=d.count(-1)
    assert (claim['n'],claim['better'],claim['worse'],claim['net'])==(n,g,l,g-l)
    p=binomtest(g,g+l,p=.5,alternative='greater').pvalue if g+l else 1.
    close(p,claim['one_sided']);close(sum(d)/n,claim['change'])
    assert sum(int(a==y) for a,y in zip(choices,labels))==claim['correct']
    assert sum(int(a==y) for a,y in zip(ref,labels))==claim['benchmark']
    # Integer multinomial coefficients and exact rational percentile boundaries
    # from paired resampling, not a second convolution of the published table.
    weights=collections.Counter()
    for j in range(n+1):
        for k in range(n+1-j):
            weights[j-k]+=math.comb(n,j)*math.comb(n-j,k)*g**j*l**k*(n-g-l)**(n-j-k)
    assert sum(weights.values())==n**n
    for idx,cut in enumerate((1,39)):
        acc=0
        for r in sorted(weights):
            acc+=weights[r]
            if acc*40>=cut*n**n:
                close(r/n,claim['ci'][idx]);break
    assert claim['supports']==(g>l and p<=.05)
    return [n,g,l,p]
def pairing(z,summary,tok,idx):
    old=data(E/'dream-history-read-20261216/inputs/mapping.json')
    hist=data(E/'dream-supply-20261216/rows.json')
    screen=data(E/'dream-history-read-20261216/checks/screen.json')
    approved=data(E/'dream-disagreement-20261216/checks/safe.json')['allow']
    reviewed={x['q']:x for x in data(C/'feasibility.json')['manifest'] if not x['training_overlap'] and not x['compared_prior']}
    join={v['prompt']:i for i,v in old.items()}
    meta={v['id']:v for v in data('private/metadata.json')}
    pair_out={v['q']:v for v in data('checks/pairs.json')}
    assert len(reviewed)==124 and len(meta)==248 and set(reviewed)==set(pair_out) and len(set(z))==len(z)
    by=collections.defaultdict(dict)
    for k,v in z.items():
        q=v['qhash'];a=v['a'];i=join[q]
        assert k==sha('dream-claim-20261221|'+q+'|'+a)
        assert i in approved and not old[i]['early_match']
        spec=screen[i+'/'+a]
        assert not spec['denied'] and not spec['historical']
        grade={r['votes'] for r in hist[i]['H'] if r['reason']=='eligible' and r['score']==5 and r['answer']==a}
        assert len(grade)==1 and grade<=set(['NN','YY'])
        val=grade.pop()[0]
        assert meta[k]['answer']==a and meta[k]['q']==q and meta[k]['chars']==v['len']
        first=old[i]['selectedH']==a
        assert reviewed[q][('prior' if first else 'rival')]==a
        by[q][int(not first)]=(k,val,v)
    opp=[];same=collections.Counter();cross=collections.Counter();pairs={}
    for q,arms in by.items():
        (ka,ga,va),(kb,gb,vb)=arms[0],arms[1]
        assert ka!=kb and reviewed[q]['type']==ga+gb
        action=int((va['y'],vb['y'])==('Y','N'))
        keep=int(va['len']>vb['len'])
        a=pair_out[q]
        assert a['type']==ga+gb and a['swap']==bool(action) and (a['prior'],a['rival'])==(ka,kb)
        assert a['prior_state']==va['y'] and a['rival_state']==vb['y'] and a['diff']==va['len']-vb['len']
        assert a['kept_good']==((ga,gb)[action]=='Y')
        assert a['good_short']==((ga,gb)[keep]=='Y') and a['good_prior']==(ga=='Y')
        cross[ga+gb]+=1
        if ga==gb:same[ga+gb]+=action;continue
        winner=int(ga=='N');bad=arms[1-winner][2];good=arms[winner][2]
        d=bad['len']-good['len']
        assert a['gap']==d and (a['bad'],a['good'])==(bad['y'],good['y'])
        close(a['q_bad'],bad['q']);close(a['q_good'],good['q'])
        pairs[q]=(arms[1-winner][0],bad,action,winner)
        opp.append((action,winner,keep,d,bad,good))
    assert cross==dict(NY=28,YN=28,NN=53,YY=15)
    for k in ('YY','NN'):
        assert same[k]==summary['same_label'][k]['actions'] and cross[k]==summary['same_label'][k]['n']
    results={}
    for layer,test in [('clear',lambda x:True),('similar',lambda x:abs(x)<=100),('bad_longer',lambda x:x>0),('bad_shorter',lambda x:x<0)]:
        sub=[v for v in opp if test(v[3])]
        if not sub:continue
        moves,labels,short,_,bad,good=zip(*sub)
        r=summary['changes'][layer]
        assert len(moves)==r['n'] and sum(moves)==r['actions']
        assert collections.Counter(x['y']+y['y'] for x,y in zip(bad,good))==r['direction']
        close(sum((x['q']>y['q'])+.5*(x['q']==y['q']) for x,y in zip(bad,good)),r['direction_continuous_only'])
        results[layer]=[boot_mc(moves,labels,[0]*len(moves),r['clear_compared_stage']),boot_mc(moves,labels,short,r['vs_short'])]
    return cross,results,pairs
def locate(pairs,result,tok,idx):
    old=data(C/'local-bound.json')['events']
    saved={v['q']:v for v in data('checks/location.json')}
    assert len(old)==len(saved)==43
    docs=data('inputs/development.json')
    hits=goods=losses=ok=avail=0
    pm=[np.array([1.]),np.array([1.])]
    cases=collections.Counter()
    for v in old:
        k,z,act,win=pairs[v['q']];r=saved[v['q']]
        assert k==r['id'] and z['a']==v['N']['answer']
        a=docs[z['j']]['a'];b,c=v['focus']['char'];p=(b+c-1)//2
        assert sha(a[b:c])==v['focus']['word']
        encoding=tok.encode(a,add_special_tokens=False)
        t=next(i for i,(l,u) in enumerate(encoding.offsets) if l<=p<u);n=len(encoding.ids)
        assert n==v['N']['n'] and t==v['focus']['token']==r['point'] and encoding.ids[t]==v['focus']['tid']
        tab=load_table('development',z['j'],idx)
        spans=[(int(row[3]),int(row[4])) for row in tab if row[0]==0]
        eligible=any(l<=t<u for l,u in spans)
        assert eligible==r['available'];avail+=eligible
        cite=z.get('cite');hit=False;probs=(0.,0.)
        if z['y']=='U':why='invalid'
        elif z['y']=='N':why='silent'
        elif cite['source']=='request':why='request'
        else:
            hit=t in range(*cite['words'])
            why='hit' if hit else 'elsewhere'
            w=cite['original_width'];legal=[l<=t<u for l,u in spans if u-l==w]
            pool=[l<=t<l+w for l in range(n-w+1)]
            assert r['N']==len(legal) and r['K']==sum(legal)
            probs=(sum(pool)/len(pool),sum(legal)/len(legal))
        assert r['reason']==why and r['hit']==hit and r['rescue']==bool(act and win) and r['harm']==bool(act and not win)
        for i,key in enumerate(('uniform','eligible')):
            f=probs[i];close(f,r[key]);pm[i]=np.convolve(pm[i],[1-f,f])
        cases[why]+=1;hits+=int(hit);goods+=act*win;losses+=act*(1-win);ok+=act*win*int(hit)
    assert cases==result['conditions']
    assert (hits,goods,losses,ok,avail)==tuple(result[k] for k in ['hit','recoveries','losses','covered_recoveries','ever_copyable'])
    passes=bool(goods and 2*ok>=goods);tails={}
    for ps,tag in zip(pm,('uniform','eligible')):
        tail=float(ps[hits:].sum());ev=float(np.dot(np.arange(len(ps)),ps))
        close(tail,result[tag]['one_sided']);close(ev,result[tag]['expected'])
        passes=passes and tail<=.05 and hits>ev;tails[tag]=[ev,tail]
    assert passes==result['pass']
    return dict(n=len(old),hits=hits,checks=tails,passed=passes)
def run():
    p=binding();rec,t=ledger();spec=data('summary.json')
    close(t,spec['time'])
    assert spec['model_uses']==rec['total_ratings'] and spec['technical_replications']==2
    index=data('inputs/index.json')
    tok=Tokenizer.from_file(str(P/p['model']/'tokenizer.json'))
    result=dict(independent_cpu=True,protocol=h('protocol.json'),source_hashes=len(data('checks/binding.json')['links']),summary=h('summary.json'),total_gpu_seconds=t,raw=h('raw/read.json'),technical_replicates=2,quality_join=False)
    route='STOP_INSTRUMENT';n=0
    for arm in ['instrument','development']:
        lookup,stat,num=read_arm(arm,rec,p,index,tok);n+=num
        m=spec['control_detail' if arm=='instrument' else 'development']
        assert m['n']==len(lookup)
        for lab in 'YNU':assert m['states'].get(lab,0)==stat.get('state_'+lab,0)
        for a,b in [('constrained_moves','constrained_moves'),('forced','forced'),('first_choice_constrained','changed_initial'),('had_constraint_change','changed_at_all')]:
            assert m[a]==stat.get(b,0)
        result[arm]=dict(records=len(lookup),raw_full_rows=num,counts=stat)
        if arm=='instrument':
            passed,cell=test_instrument(lookup,spec['control'])
            result['controls']=cell
            if not passed:
                assert not file('raw/development.json').exists() and 'development' not in spec
                break
            assert data('checks/instrument.json')['checked']<=data('raw/development.json')['at']
        else:
            valid=stat.get('state_U',0)<=12 and min(stat.get('state_Y',0),stat.get('state_N',0))>0
            assert valid==spec['validity']
            route='STOP_READOUT'
            if not valid:
                assert not file('checks/pairs.json').exists() and 'changes' not in spec
                break
            cross,layers,opposite=pairing(lookup,spec,tok,index)
            point=locate(opposite,spec['location'],tok,index)
            result.update(quality_join=True,counts=cross,contrasts=layers,points=point)
            good=all(g>l and p1<=.05 for _,g,l,p1 in layers['clear'])
            route='STOP_SELECTION' if not good else 'STOP_LOCALIZATION' if not point['passed'] else 'REVIEW_NEW_EVIDENCE_ONLY'
    assert route==spec['phase'] and spec['protocol']==result['protocol']
    assert rec['total_ratings']==len(list(file('raw').glob('*.npy')))==sum(result[arm]['records'] for arm in index if arm in result)
    result.update(route=route,full_logits_rows=n,ok=True,verifier=h(Path(__file__)))
    keep(result);print(route,n,'logit rows checked')
if __name__=='__main__':run()
