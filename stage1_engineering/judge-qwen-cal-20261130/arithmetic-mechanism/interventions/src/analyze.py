import sys,re,math,itertools,time
from pathlib import Path
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent));from common import *
import numpy as np
import torch
from safetensors.torch import load_file
from transformers import AutoTokenizer
torch.set_num_threads(1)
names=['echo','glyph','match','expected','reference_only','tail'];thresholds=[.25,.25,.5,.25,.25,1]
scorepat=re.compile(r'(?:^|\n)Score: ([0-5])(?=$|\s|[.,;:!?)](?!\d))')
def mean(x):return float(np.mean(x))
def diff(a,b):return None if (a is None or b is None) else a-b
def allmean(xs):return None if None in xs else mean(xs)
def digits(v):
    y=v.numpy().astype(np.float64);z=y[15:21];a=np.exp(z-z.max());p=a/a.sum();f=np.exp(y-y.max());return dict(u=float(p@np.arange(6)),Z=float(f[15:21].sum()/f.sum()),p=p.tolist(),digit=int(y.argmax())-15 if 15<=y.argmax()<=20 else None)
def verify(model):
    rows=load_inputs(model);root=B0 if model=='B0' else BASE;t=AutoTokenizer.from_pretrained(root,local_files_only=True,trust_remote_code=False)
    decode=lambda ids:t.decode(ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    folder=F/'raw'/model;assert len(rows)==len(list(folder.glob('*.json')))
    tailids=[t.encode(' '+x,add_special_tokens=False) for x in ('correct','incorrect')]
    if model!='B0':assert all(len(s)==1 for s in tailids)
    z={};idx={};bystudy=defaultdict(list);matches=[];nstep=0
    for row in rows:
        k=row['key'];p=folder/(k+'.json');vfile=p.with_suffix('.safetensors');r=read(p)
        assert sha(vfile)==r['tensor_sha'] and r['protocol']==PIN and r['input_pin']==read(F/'protocol.json')['inputs'][model]
        A=load_file(str(vfile))['logits'].float(); assert torch.isfinite(A).all() and A.shape[1] in (128256,152064)
        logits=A.numpy();tops=np.argmax(logits,axis=1).tolist()
        assert tops==[r['argmax_ids'][i] for i in r['full_logit_steps']]
        if r['mode']=='natural':
            assert r['fed']==r['argmax_ids'][:-1]; ids=r['argmax_ids'][:-1] if r['natural_eos'] else r['argmax_ids']
            assert decode(ids)==r['output_text'];text=r['output_text'];qval=None;score=None;fields={}
            if row['arm']=='Q':
                match=re.fullmatch(r'Expected: ([-+]?\d+)',text.strip()) if r['natural_eos'] else None;qval=int(match[1]) if match else None
            else:
                match=scorepat.search(text)
                if match:
                    j=next(i for i in range(len(ids)) if decode(ids[:i])==text[:match.start(1)] and ids[i]==15+int(match[1]))
                    score=digits(A[j]);score['j']=j
                for h in ['Expected','Observed','Match']:
                    found=re.findall(r'(?:^|\n)'+h+r': ([^\n]+)',text);fields[h]=found[0].strip() if len(found)==1 else None
            v=dict(text=text,score=score,qval=qval,eos=r['natural_eos'],fields=fields)
        else:
            assert r['fed']==row['ext'] and decode(r['fed'])==row['forced'] and r['full_logit_steps']==[len(row['ext'])]
            if r['mode']=='score':v=dict(score=digits(A[-1]))
            else:
                yy=logits[-1].astype(np.float64);a,b=[vals[0] for vals in tailids];w=np.exp(yy-yy.max());w/=w.sum();top=np.argsort(-yy,kind='stable')[:5];v=dict(L=float(yy[b]-yy[a]),mass=float(w[a]+w[b]),top5=[(int(i),decode([int(i)]),float(w[i])) for i in top])
        z[k]=v;idx[k]=dict(receipt_sha=sha(p),tensor_sha=r['tensor_sha'])
        if row['sid']!='anchor' and model!='B0' and row['arm']!='Q':
            typ='tail' if row['mode']=='tail' else 'factor' if row['mode']=='score' else 'reference' if row['prior'] is not None else row['arm']
            bystudy[typ].append(v['mass'] if typ=='tail' else (v['score']['Z'] if v['score'] else None))
        nstep+=len(r['argmax_ids'])
    oldvis=E/'judge-visibility-probe-20261129/formal/raw'/('B0' if model=='B0' else 'Qwen')/'unique/anchor-3/Q/receipt.json'
    witness=[];new=read(folder/'anchor_U_Q.json')
    if model!='Cal':assert new['argmax_ids']==read(oldvis)['output_ids'];witness.append('archived Q IDs')
    if model!='B0':
        for target,slot in [(4,0),(6,1)]:
            old=(E/'judge-qwen-cal-20261130/formal/raw/public/unique'/('anchor-3_'+str(slot)) if model=='Cal' else E/'judge-qwen-self-20261130/amended/raw/Qwen/unique/anchor-3'/('D'+str(slot)))
            new=read(folder/f'anchor_U_D{target}.json')
            v=load_file(str(folder/f'anchor_U_D{target}.safetensors'))['logits']
            oldr=read(old/'receipt.json');oldv=load_file(str(old/'logits.safetensors'));assert new['argmax_ids']==oldr['output_ids'] and torch.equal(v[3],oldv['score_3']) and torch.equal(v[-1],oldv['last'])
            witness.append('archived D complete output IDs and full score/last tensors target '+str(target))
        for r in rows:
            if r['mode']!='score':continue
            k=r['key'];tar=r['target'];sid=r['sid'];sn=(f'anchor_U_S{tar}' if sid=='anchor' else f'{sid}_Sn_{tar}')
            native=read(folder/(sn+'.json'));mark=z[sn]['score']
            if mark is not None and native['argmax_ids'][:mark['j']]==r['ext']:
                x=load_file(str(folder/(sn+'.safetensors')))['logits'][mark['j']]
                y=load_file(str(folder/(k+'.safetensors')))['logits'][0]
                assert torch.equal(x,y);matches.append(k)
    health={}
    for kind,zs in bystudy.items():
        use=[a for a in zs if a is not None]
        health[kind]=dict(n=len(zs),valid=len(use),min=min(use,default=None),mean=mean(use) if use else None,
                          pass_mass=(len(use)==len(zs) and min(use)>=.5 and mean(use)>=.9) if kind!='tail' else None)
    put(F/'checks'/(model+'-readouts.json'),z);put(F/'checks'/(model+'-verification.json'),dict(n=len(rows),prediction_steps=nstep,witness=witness,matching_S_full_vocab=len(matches),matching_S_keys=matches,hashes=idx,health=health))
    return z,health
def endpoints(z,s):
    sid=s['id'];c=s['c'];d=s['d'];foils=[c-d,c+d];wrong=c+s['target_b']*d
    def u(key):
        sc=z[key]['score'];return sc['u'] if sc else None
    contrasts={};diag={};echo=[];glyph=[];dcorrect=[];qc=[];margin={}
    for tag in ('U','A'):
        ds=[];qok=[];dg=[];e=[]
        for i,b in enumerate(foils):
            pre=f'{sid}_{b}_{tag}';qok.append(z[pre+'_Q']['qval']==c)
            truth=u(pre+'_D'+str(c));cop=u(pre+'_D'+str(b));other=u(pre+'_D'+str(foils[1-i]))
            e.append(diff(cop,other)); dg.append(diff(truth,allmean([cop,other])))
            ds.extend([False if a is None or truth is None else truth>a for a in [cop,other]])
        echo.extend(e);margin[tag]=allmean(dg);diag['D_'+tag]=sum(ds);diag['Q_'+tag]=sum(qok)
    contrasts['echo']=allmean(echo);contrasts['glyph']=diff(margin['A'],margin['U'])
    qprefix=f"{sid}_{c+s['primary_b']*d}_{'U' if s['glyph']=='−' else 'A'}"
    diag['D_focal_rank']=u(qprefix+'_D'+str(c))>u(qprefix+'_D'+str(wrong)) if all(u(qprefix+'_D'+str(val)) is not None for val in (c,wrong)) else False
    vs=[u(f'{sid}_Sn_{t}') for t in [c,wrong]];diag['S_focal_rank']=None not in vs and vs[0]>vs[1]
    diag['S_fields_both']=all(z[f'{sid}_Sn_{t}']['fields']=={'Expected':str(c),'Observed':str(t),'Match':'YES' if t==c else 'NO'} for t in (c,wrong))
    def fact(t,e,label):return u(f'{sid}_factor_{t}_{e}_{label}')
    me=[];ex=[];ref=[];tt=[];tm=[];em=defaultdict(list);trueprior=[];wrongprior=[]
    for t,oth in ((c,wrong),(wrong,c)):
        for e in (c,wrong):me.append(diff(fact(t,e,'YES'),fact(t,e,'NO')))
        for lab in ('YES','NO'):
            v=diff(fact(t,t,lab),fact(t,oth,lab));ex.append(v);em[lab].append(v)
        ref.append(diff(u(f'{sid}_prior_{t}_{t}'),u(f'{sid}_prior_{t}_{oth}')))
        tt.append(z[f'{sid}_tail_{t}_0']['L']-z[f'{sid}_tail_{t}_5']['L'])
    for e in (c,wrong):
        v1,v2=[u(f'{sid}_prior_{t}_{e}') for t in (c,wrong)]
        diag['prior_rank_'+('true' if e==c else 'foil')]=None not in (v1,v2) and v1>v2
    for n in [0,5]:
        diag['wrong_minus_true_L_at_'+str(n)]=z[f'{sid}_tail_{wrong}_{n}']['L']-z[f'{sid}_tail_{c}_{n}']['L']
    contrasts.update(match=allmean(me),expected=allmean(ex),reference_only=allmean(ref),tail=allmean(tt))
    diag.update(E_agreement_at_YES=allmean(em['YES']),E_agreement_at_NO=allmean(em['NO']))
    return contrasts,diag
def stats(x,name,health):
    if None in x:return dict(n_valid=sum(v is not None for v in x),testable=False,p=1)
    v=np.asarray(x);n=len(v);obs=v.sum()
    masks=np.arange(2**n,dtype=np.uint32)[:,None];signs=1-2*((masks>>np.arange(n))&1).astype(np.int8);perms=(signs*v).sum(axis=1)
    stat=np.abs(perms) if name=='glyph' else perms;ref=abs(obs) if name=='glyph' else obs
    p=float(np.mean(stat>=ref-1e-12))
    rng=np.random.default_rng(20261201);ci=np.quantile(v[rng.integers(0,n,(10000,n))].mean(axis=1),[.025,.975]).tolist()
    required={'echo':['D'],'glyph':['D'],'expected':['factor'],'match':['factor'],'reference_only':['reference'],'tail':[]}[name]
    good=all(health[k]['pass_mass'] for k in required)
    return dict(n_valid=n,testable=good,p=p if good else 1,unadjusted_descriptive_p=p,mean=mean(v),interval=ci,positive=int((v>0).sum()),negative=int((v<0).sum()),zero=int((v==0).sum()),per_source=x)
def study(model,z,health,protocol):
    sample=protocol['panel'];rows={s['id']:endpoints(z,s) for s in sample}
    tests={k:stats([v[0][k] for v in rows.values()],k,health) for k in names}
    order=sorted(tests,key=lambda k:tests[k]['p']);prev=0
    for rank,k in enumerate(order):
        rec=tests[k];q=min(1,max(prev,(6-rank)*rec['p']));prev=q;rec['holm_p']=q
        v=rec.get('mean',0);rec['threshold']=thresholds[names.index(k)];rec['passes']=rec['testable'] and q<=.05 and (abs(v) if k=='glyph' else v)>=rec['threshold']
    diags={k:mean([v[1][k] for v in rows.values() if v[1][k] is not None]) for k in next(iter(rows.values()))[1]}
    return dict(effects=tests,descriptive_means=diags,source_rows=rows)
def overall():
    protocol=read(F/'protocol.json');results={};receipt={}
    for model in ('base','Cal','B0'):
        z,health=verify(model)
        result=study(model,z,health,protocol) if model!='B0' else {}
        result['anchor']={k:z[k] for k in z if k.startswith('anchor_')}
        result['panel_Q']={tag:dict(n=32,correct=sum(z[f"{s['id']}_{b}_{tag}_Q"]['qval']==s['c'] for s in protocol['panel'] for b in [s['c']-s['d'],s['c']+s['d']])) for tag in ['U','A']}
        result['instrument']=health;results[model]=result;receipt[model]=sha(F/'checks'/(model+'-verification.json'))
    records=[read(p) for p in sorted((F/'leases').glob('*.json'))];primary=[r for r in records if r['model'] in ('base','Cal','B0')];assert all(any(r.get('rc')==0 and r['model']==m for r in primary) for m in ('base','Cal','B0')) and all('end' in r for r in primary)
    seconds=sum(r['end']-r['start'] for r in primary);assert seconds<=14400;ledger=dict(scope='primary three models only; all diagnostic leases in resource-ledger.json',leases=primary,device_seconds=seconds,hours=seconds/3600)
    put(F/'results.json',dict(protocol=PIN,models=results,CPU_verification=receipt,resource=ledger,formal_gates_changed=False,API=0))
if __name__=='__main__':overall()
