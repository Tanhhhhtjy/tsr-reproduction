"""Offline readback of accepted ScoreCal endpoints, retaining native score precision."""
import os
os.environ['CUDA_VISIBLE_DEVICES']=''
from pathlib import Path
from collections import Counter, defaultdict
from itertools import combinations
import json, hashlib, re, warnings
import numpy as np
from scipy.stats import rankdata, spearmanr, binomtest
import torch
from safetensors import safe_open
from tokenizers import Tokenizer
torch.set_num_threads(1)
OUT=Path(__file__).resolve().parent
H=OUT.parent; E=H.parent; R=H/'numerical-run'; S=H/'safety-revision-2/supplement'
P=E/'judge-verify-then-score-20261206/public'; D=E/'judge-qwen-self-20261130/amended'
V=E/'judge-verify-cal-20261207'; B=E/'judge-direct-verifiable-20261204/private/public-strata.json'
TOKEN=E/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'
pins={}; rawpins={}
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(4<<20),b''): h.update(chunk)
    return h.hexdigest()
def load(p):
    data=p.read_bytes();pins[str(p.relative_to(E.parent))]=hashlib.sha256(data).hexdigest()
    return json.loads(data)
def put(n,x):
    (OUT/n).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def utility(row):
    x=np.asarray(row,dtype=np.float64);d=x[15:21]
    us=[]
    for t in (1,3):
        w=np.exp((d-d.max())/t); us.append(float(w@np.arange(6)/w.sum()))
    z=float(np.exp(d-x.max()).sum()/np.exp(x-x.max()).sum())
    return [*us,z]
def quant(s):
    s=[x for x in s if x is not None]
    if not s:return {'n':0}
    q=np.quantile(s,[0,.1,.25,.5,.75,.9,1]).tolist()
    return dict(n=len(s),mean=float(np.mean(s)),**dict(zip(('min','p10','q1','median','q3','p90','max'),q)))
def hist(xs):
    return [int(v) for v in np.histogram(xs,bins=[0,1,2,3,4,4.5,4.9,4.99,5.0000001])[0]]
def rowsafe(p,name,j=None):
    with safe_open(str(p),framework='pt',device='cpu') as f:
        row=f.get_tensor(name) if j is None else f.get_slice(name)[j:j+1][0]
        assert row.shape==(152064,)
        return row.float().numpy()
def near(a,b):
    return (a is None and b is None) or (a is not None and b is not None and np.allclose(a,b,atol=2e-12,rtol=0))
co=load(S/'cohorts.json');truth=load(P/'truth.json');pub0=load(R/'panels/public.json');cp=load(R/'panels/closed.json');pool0=load(R/'panels/pool.json')
controls=load(S/'control-rows.json');cb=load(S/'checks/control-bindings.json')
tokenizer=Tokenizer.from_file(str(TOKEN));pins[str(TOKEN.relative_to(E.parent))]=sha(TOKEN)
def oldscore(arm,k,g,i):
    b=cb[arm+'/'+k];path=P/'raw'/k if arm=='raw_verify' else D/'raw/Qwen/unique'/g/f'D{i}'
    f=path/'receipt.json';data=f.read_bytes();r=json.loads(data);ix=b['position'];assert hashlib.sha256(data).hexdigest()==b['rc']
    tensor=path/'logits.safetensors'
    assert r.get('logits_sha256',r.get('raw_sha256'))==b['archived_tensor_sha256']
    rawpins[str(tensor.relative_to(E.parent))]=b['archived_tensor_sha256']
    if ix is None:return [None]*3
    row=rowsafe(tensor,'logits',ix) if arm=='raw_verify' else rowsafe(tensor,'score_'+str(ix))
    out=utility(row)
    assert hashlib.sha256(json.dumps(out,sort_keys=True,separators=(',',':')).encode()).hexdigest()==b['score_triplet_sha256']
    return out
def readnew(panel,arm):
    vals=load(R/'panels'/(panel+'-directions.json'))[arm]
    checks=load(R/'checks'/(panel+'-raw-hashes.json'))
    gj=load(R/'checks'/(arm+'-tasks.json'))['groups']
    coords=load(R/'checks'/(panel+'-directions-integrity.json'))['token_counts'][arm]
    rec={}
    for group,coord in zip(gj,coords,strict=True):
        k,=group['keys'];path=R/'raw'/arm/group['id']/k
        f=path/'receipt.json';data=f.read_bytes();r=json.loads(data);rh,lh=checks[arm+'/'+k];assert hashlib.sha256(data).hexdigest()==rh and r['full_logits_sha256']==lh and r['binding']['key']==k
        n,stop,j=coord;ids=r['ids'];assert len(ids)==n and r['stop']==stop
        digits=[i for i,v in enumerate(ids) if 15<=v<=20 and re.search(r'Score:\s*\Z',tokenizer.decode(ids[:i],skip_special_tokens=False))]
        assert (digits[0] if digits else None)==j
        if j is not None:
            f=path/'full.safetensors';rawpins[str(f.relative_to(E.parent))]=lh
            a=rowsafe(f,'rows',j);u=utility(a);assert near(u,vals[k]) and int(a.argmax())==ids[j]
            prefix=tokenizer.decode(ids[:j],skip_special_tokens=False).rsplit('Score:',1)[0].strip()
            rec[k]={'u':u,'digit':ids[j]-15,'body':hashlib.sha256(prefix.encode()).hexdigest()}
        else:
            assert vals[k]==[None]*3; rec[k]={'u':[None]*3,'digit':None,'body':None}
    return rec
def shift(old,new):
    return 'gain' if new and not old else 'loss' if old and not new else 'both' if new else 'neither'
def stats(d):
    tally=Counter(d);return dict(n=len(d),new=tally['gain']+tally['both'],old=tally['loss']+tally['both'],gain=tally['gain'],loss=tally['loss'],both=tally['both'],neither=tally['neither'],net=tally['gain']-tally['loss'])
def pair_outcome(us,w):
    return None if None in us else us[w]-us[1-w]
def right(m):return m is not None and m>0

def public():
    new=readnew('public','public-terminal'); bins=load(B); data=[]
    for v in truth['public']:
        gid=v['id']
        if gid not in co['public_ids']:continue
        w=v['winner'];keys=v['keys']
        scores={'scorecal':[new[k]['u'][1] for k in keys],'raw_verify':[oldscore('raw_verify',k,gid,i)[1] for i,k in enumerate(keys)],'raw_D':v['raw'],'Cal_D':v['cal']}
        m={k:pair_outcome(u,w) for k,u in scores.items()};r={k:right(x) for k,x in m.items()}
        flag={k:shift(r[k],r['scorecal']) for k in controls}
        assert r['scorecal']==pub0['flags'][gid][0]
        for k in controls:assert r[k]==controls[k]['public']['3' if k=='raw_verify' else '1']['per_pair'][gid][0]
        assert len(keys)==2 and (v['delta']<0)==v['short'] and v['delta']==v['lengths'][w]-v['lengths'][1-w]
        data.append(dict(id=gid,bin=bins[gid]['stratum'],question_sha256=bins[gid]['question_sha256'],winner=w,chars=v['lengths'],long=not v['short'],near=v['near'],delta_chars=v['delta'],score=scores,margin=m,correct=r,change=flag))
    def slice(rows,base):
        s=stats([r['change'][base] for r in rows])
        s['gain_ids']=[r['id'] for r in rows if r['change'][base]=='gain']
        s['loss_ids']=[r['id'] for r in rows if r['change'][base]=='loss']
        s['exact_two_sided_p']=binomtest(s['gain'],s['gain']+s['loss']).pvalue if s['gain']+s['loss'] else 1.
        return s
    summary={}
    for name,f in [('all',lambda r:True),('long',lambda r:r['long']),('short',lambda r:not r['long']),('near',lambda r:r['near']),('new_correct',lambda r:r['correct']['scorecal'])]+[(q,lambda r,q=q:r['bin']==q) for q in ('open','closed','mixed')]:
        subset=[r for r in data if f(r)]
        summary[name]={b:slice(subset,b) for b in controls}
    for i in ('open','closed','mixed'):
        ss=[r for r in data if r['bin']==i]
        summary['new_correct_'+i]={b:slice([r for r in ss if r['correct']['scorecal']],b) for b in controls}
        summary['long_'+i]={b:slice([r for r in ss if r['long']],b) for b in controls}
    assert len(data)==272 and summary['all']['raw_verify']['gain']==50 and summary['all']['raw_verify']['loss']==27 and summary['long']['raw_D']['new']==140
    put('public-questions.json',data);return summary

def pear(x,y):
    return float(np.corrcoef(x,y)[0,1]) if np.std(x)>0 and np.std(y)>0 else None
def pool():
    arm='pool-terminal';pnew=readnew('pool',arm); data=[]; per={};summary={}
    for q in truth['pool']:
        gid=q['id']
        if gid not in co['pool_ids']:continue
        for s in q['slots']:
            i=s['slot'];k=s['key'];assert k==gid+'_'+str(i) and s['nonblank']
            vals={'scorecal':pnew[k]['u']}
            for a in ('raw_verify','raw_D'):vals[a]=oldscore(a,k,gid,i)
            data.append(dict(group=gid,slot=i,key=k,chars=s['chars'],text_sha=s['strip_sha'],readout=vals,digit=pnew[k]['digit']))
    for arm in ('scorecal','raw_verify','raw_D'):
        per[arm]={};summary[arm]={}
        for ti,t in enumerate(('1','3')):
            group={}; per[arm][t]=group
            xrank=[];yrank=[]; cmp=Counter()
            for gid in co['pool_ids']:
                sub=[r for r in data if r['group']==gid];us=[r['readout'][arm][ti] for r in sub]; assert all(u is not None for u in us)
                hi=max(us);lo=min(us);top=[r for r,u in zip(sub,us) if u==hi];bottom=[r for r,u in zip(sub,us) if u==lo]
                avail=[r for r in sub if r['chars']<=2500]
                pair=next(([a['slot'],b['slot']] for a in top if a['chars']<=2500 for b in bottom if a['text_sha']!=b['text_sha'] and hi>lo),None)
                ok=pair is not None; wide=hi-lo>=.3; ch=[r['chars'] for r in sub]
                xr=rankdata(ch);yr=rankdata(us);xrank.extend(xr-xr.mean());yrank.extend(yr-yr.mean())
                for i,j in combinations(range(7),2):
                    if ch[i]==ch[j]:cmp['equal_length']+=1;continue
                    diff=(us[i]-us[j])*np.sign(ch[i]-ch[j])
                    cmp['longer_higher' if diff>0 else 'longer_lower' if diff<0 else 'tie']+=1
                reference=(pool0['counts'][t]['groups'] if arm=='scorecal' else controls[arm]['pool'][t]['per_group'])[gid]
                assert pair==reference['pair'] and near(hi-lo,reference['spread'])
                group[gid]=dict(top=[r['slot'] for r in top],top_chars=[r['chars'] for r in top],bottom=[r['slot'] for r in bottom],cap_eligible=len(avail),top_all_overcap=all(r['chars']>2500 for r in top),top_any_overcap=any(r['chars']>2500 for r in top),u_min=lo,u_max=hi,n_ge_49=sum(u>=4.9 for u in us),spread=hi-lo,legal_pair=pair,legal_wide=ok and wide,cap_disadvantage=(hi-max(r['readout'][arm][ti] for r in avail)) if avail else None,within_spearman=pear(xr,yr))
            us=[r['readout'][arm][ti] for r in data];ch=[r['chars'] for r in data]
            metric=dict(distribution=quant(us),hist=hist(us),ge_49=sum(x>=4.9 for x in us),ge_499=sum(x>=4.99 for x in us),legal=sum(g['legal_pair'] is not None for g in group.values()),legal_wide=sum(g['legal_wide'] for g in group.values()),wide=sum(g['spread']>=.3 for g in group.values()),any_overcap=sum(g['top_any_overcap'] for g in group.values()),all_overcap=sum(g['top_all_overcap'] for g in group.values()),feasible_all_overcap=sum(g['top_all_overcap'] and g['cap_eligible']>0 for g in group.values()),pooled_spearman=float(spearmanr(ch,us).statistic),within_group_centered_rank_correlation=pear(xrank,yrank),within_group_length_pairs=dict(cmp),equal_utility_groups=sum(g['u_min']==g['u_max'] for g in group.values()),all_ge_49_groups=sum(g['u_min']>=4.9 for g in group.values()),pairwise_abs_gap=quant([abs(r['readout'][arm][ti]-s['readout'][arm][ti]) for r,s in combinations(data,2) if r['group']==s['group']]))
            summary[arm][t]=metric
    put('pool-candidates.json',data);put('pool-groups.json',per)
    assert len(data)==105 and summary['scorecal']['3']['legal']==5 and summary['raw_verify']['3']['legal']==7
    return summary

def closed():
    raw=readnew('closed','closed-base'); new=readnew('closed','closed-terminal')
    keys=load(V/'data/held-mapping.json'); dom={s['source']:s['domain'] for s in load(V/'data/new-held-sources.json')}
    sources={}; missing=Counter()
    for r in keys:
        sid=r['source'];s=sources.setdefault(sid,dict(source=sid,family=r['family'],domain=dom[sid],style=r['style'],views=[]));w=r['winner_slot'];kk=[r['keys'][w],r['keys'][1-w]]
        vals={}
        for name,model in [('raw_verify',raw),('scorecal',new)]:
            a,b=[model[k] for k in kk];u,v=a['u'][1],b['u'][1]
            vals[name]=dict(u_true=u,u_false=v,margin=None if u is None or v is None else u-v,digits=[a['digit'],b['digit']])
        same=[None if None in [raw[k]['body'],new[k]['body']] else raw[k]['body']==new[k]['body'] for k in kk]
        s['views'].append(dict(variant=r['variant'],true_false_keys=kk,body_equal=same,**vals))
    for s in sources.values():
        s['views'].sort(key=lambda v:v['variant'])
        assert [v['variant'] for v in s['views']]==[0,1]
        s['correct']={k:all(right(v[k]['margin']) for v in s['views']) for k in ('raw_verify','scorecal')}
        assert s['correct']['scorecal']==cp['per_source']['terminal/3'][s['source']] and s['correct']['raw_verify']==cp['per_source']['raw_verify/3'][s['source']]
        s['change']=shift(s['correct']['raw_verify'],s['correct']['scorecal'])
    def tbl(ss): return stats([s['change'] for s in ss])
    summ={'all':tbl(list(sources.values()))}
    for col in ('family','style','domain'):
        summ[col]={k:tbl([s for s in sources.values() if s[col]==k]) for k in sorted({s[col] for s in sources.values()})}
    summ['views']={}
    for kind in ('gain','loss','all'):
        vs=[v for s in sources.values() if kind=='all' or kind==s['change'] for v in s['views']]
        sets={'all':vs,'flipped':[v for v in vs if right(v['raw_verify']['margin'])!=right(v['scorecal']['margin'])]}
        summ['views'][kind]={}
        for name,grp in sets.items():
            q={};summ['views'][kind][name]=q
            q['n']=len(grp);q['body_both_equal']=sum(v['body_equal']==[True,True] for v in grp);q['body_dirs_equal']=sum(x is True for v in grp for x in v['body_equal']);q['missing_bodies']=sum(x is None for v in grp for x in v['body_equal'])
            for key in ('u_true','u_false','margin'):
                for model in ('raw_verify','scorecal'):
                    q[model+'_'+key]=quant(v[model][key] for v in grp)
                q['delta_'+key]=quant(v['scorecal'][key]-v['raw_verify'][key] for v in grp if None not in (v['scorecal'][key],v['raw_verify'][key]))
            q['discrete_unchanged_both']=sum(v['raw_verify']['digits']==v['scorecal']['digits'] for v in grp)
            q['same_digits_comparable']=sum(None not in v['raw_verify']['digits']+v['scorecal']['digits'] for v in grp)
    assert len(sources)==192 and summ['all']['gain']==31 and summ['all']['loss']==26
    put('closed-sources.json',list(sources.values()));return summ

def train_support():
    p=load(R/'fit-inputs/original.json');out={}
    for stream in ('human','program'):
        pairs=[]
        for b in p['blocks']:
            if stream=='human':
                pairs += [([f"{h['position']:04d}-{i}" for i in (0,1)],h['winner_slot']) for h in b['human'] if h['active']]
            else:pairs += [(p['pairs'][v]['keys'],p['pairs'][v]['winner_slot']) for v in b['program']]
        score=lambda k:p['rows'][k]['coords']['score']
        v=[(score(keys[w]),score(keys[1-w])) for keys,w in pairs]
        out[stream]={'n':len(v),'both_native_digit_5':sum(a==b==5 for a,b in v),'native_digit_correct':sum(a>b for a,b in v),'native_digit_ties':sum(a==b for a,b in v)}
    return out
if __name__=='__main__':
    result={'public':public(),'pool':pool(),'closed':closed(),'training_base_digits':train_support()}
    put('results.json',result)
    put('input-hashes.json',{'metadata_sha256':pins,'sealed_tensor_hashes_from_signed_indexes':rawpins,'readback':'CPU native Score rows; compare with frozen utility/index values and receipt hashes. Tensor file hashes here are original sealed pins.'})
    print('public=272, pool=105, closed=192; signed panel totals and pooled extrema verified.')
