"""Independent D4 replay from raw BF16 vocabulary tapes, including entry-stop paths."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import jobs,truth,layout,templates,gates,coordinates,native,re,math
import numpy as np
sys.path.append(str(FIT/'v4r/src'))
from audit_sampling import logits,restore
from audit_io import incremental
def replay(st,ui):
    m=read(stage_dir(st)/'manifest.json')
    doc=read(D/'seals'/(st+'.json'))
    assert doc['protocol']==pin() and doc['manifest']==hashfile(stage_dir(st)/'manifest.json')
    assert doc['index']==hashfile(D/'seals'/(st+'-index.json'))
    rows=read(D/'seals'/(st+'-index.json'))
    items=jobs.load_inputs(st)
    seen={};n=0
    for gid,h in doc['receipts'].items():
        p=D/'raw'/st/gid
        assert hashfile(p/'receipt.json')==h
        r=read(p/'receipt.json')
        assert r['stage']==st and r['protocol']==pin() and r['adapter']==(st in (T,V,U))
        assert r['input']==m['batches'][gid]['sha'] and r['uuid']==UIDS[r['rank']]
        if r['adapter']:assert r['adapter_digest']==read(D/'training/done-0.json')['final']
        for k,x in r['rows'].items():
            assert k not in seen and rows[k]==dict(batch=gid,row=x)
            req=items[k]
            assert x['layout']==req['sha'] and req['seed']is None and req['ref_digest']==x['ref_digest']
            y=x['ids'];n+=len(y)
            assert len(y)<=x['cap']==jobs.capacity(st,req) and (x['stop']=='EOS')==(y[-1] in END)
            assert all(t not in END for t in y[:-1])and(y[-1]in END or len(y)==x['cap'])
            mat=logits(p/(k+'.safetensors'),x['logits_sha256'],len(y))
            for i in range(0,len(y),8):
                f=restore(mat[i:i+8])
                assert np.isfinite(f).all()and f.argmax(1).tolist()==y[i:i+8]
            seen[k]=incremental(ui,st,k,req,x,mat)
            seen[k]['tape']=y
    assert len(seen)==len(rows)==len(items)==doc['requests'] and n==doc['tokens']
    write(D/'analysis'/('raw-'+st+'.json'),seen)
    return seen,dict(directions=len(seen),tokens=n,cap=doc['caps'],hash=hashfile(D/'seals'/(st+'.json')))
def source_counts(w,success):
    ids={r['source'] for r in w.values()}
    # Any wrong or unreadable view fails its source.
    miss={r['source']for k,r in w.items()if not success[k]}
    return len(ids-miss)
def exact_q(w,y,ui,st):
    good={};cap=0
    ns=read(D/'seals'/f'{st}-notes.json')
    for k,r in w.items():
        t=y[jobs.qid(k,st)]['tape']
        gold=truth.parse(r['question'])['value']
        assert gold==r['gold']
        line=ui.decode(coordinates.independently_extract(ui,t)).strip()
        cap+=int(t[-1]not in END)
        val=bool(re.fullmatch(r'Reference:\s*'+re.escape(gold),line)and t[-1]in END)
        assert val==templates.q_anchor(ns[k],r['gold'])
        good[k]=val
    f=read(D/'seals'/f'check-{st}.json')['counts']
    assert (f['both'],f['views'],f['cap'])==(source_counts(w,good),sum(good.values()),cap)
    return f,good
def verify_learning():
    r=D/'training';cfg=read(r/'package.json');tot=Counter()
    assert hashfile(r/'package.json')==read(D/'seals/training.json')['package']
    initial=read(r/'start-0.json')['initial_kl']
    assert initial==[0.]*4
    fin=[read(r/f'done-{i}.json')for i in range(2)]
    assert fin[0]['final']==fin[1]['final']!=fin[0]['init']==fin[1]['init']
    for n in range(1,49):
        a,b=(read(r/f'steps/{n:02d}-{i}.json') for i in range(2))
        assert a['signature']==b['signature']==idh(cfg['steps'][n-1]) and a['gram']==b['gram']
        assert a['all_states_cuda'] and b['all_states_cuda'] and all(math.isfinite(v)for v in a['gram']+[a['combined'],a['clip_norm']])
        for e in a['losses']+b['losses']:
            assert math.isfinite(e['value'])
            tot[e['sub']]+=e['weight']/48
            if n==1 and e['component'].endswith('_kl'):assert e['value']==0
        for a0 in [a,b]:
            for row in a0['pairs']:
                x,y,loss,margin,sym,*_=row
                assert abs(sym-((x+y)**2 if abs(x+y)<=2 else 4*abs(x+y)-4)/48)<1e-8
    target=dict(human=.42,program=.18,q_obj_kl=.06,C=.08,verdict=.02,focus_kl=.04,compare_kl=.10,dialogue_kl=.10)
    assert tot.keys()==target.keys() and all(abs(tot[k]-v)<1e-12 for k,v in target.items())
    assert not any(p for p in r.rglob('*')if p.suffix in ['.pt','.bin','.safetensors'])
    return dict(steps=48,initial_KL=initial,integrated=tot,finite=True,all_state_gpu=True,init=fin[0]['init'],last=fin[0]['final'])
def main():
    clear_devices();verify_pin();ui=jobs.interface();w,h,pg,hp=jobs.corpus()
    tape={};counts={};est={};results={};g1={};g2={};g3={};worst=None
    for st in STAGES:
        if not (D/'seals'/(st+'.json')).exists():break
        tape[st],counts[st]=replay(st,ui)
    pre,first=exact_q(w,tape[Q],ui,Q);est['base_Q']=pre
    routes=Counter()
    for k in h:
        tok=tape[Q][jobs.qid(k)]['tape']
        terminal=ui.decode(coordinates.independently_extract(ui,tok)).lstrip()
        routes['Focus' if terminal.startswith('Focus:') else 'Reference' if terminal.startswith('Reference:')else 'none']+=1
    assert sum(routes.values())==16 and routes==pre['mixed_endings'] and routes['Focus']==pre['mixed_focus']
    g1=gates.g1(pre['both'],pre['views'],pre['cap'],routes['Focus'])
    assert g1==read(D/'seals/check-blind.json')['gates']
    assert all(g1.values())==(pre['both']>=40 and pre['views']>=86 and pre['cap']<=1 and routes['Focus']>=14)
    for st in [B,U]:
        if st not in tape:continue
        checks=gates.mixed(ui,st)
        vals=0
        for k in h:
            lines=' '.join(ui.decode(eosfree(tape[st][jobs.bid(k,'human',j,st)]['tape']))for j in (0,1))
            bad=bool(re.search(r'\b(claims?|reference|verdict|match|mismatch)\b|\b(listed|selected)\s*:',lines.casefold()))
            assert bad==checks['witness'][k]['intrusion']
            vals+=bad
        est[st+'_leak']=vals
        g3[st+'_leak<=1']=vals<=1
    if (D/'seals/native.json').exists():
        z=read(D/'seals/native.json')
        assert z['count']==sum(v=='ok'for v in z['views'].values()) and len(z['views'])==48
        est['native']=z['count'];g3['native>=44']=z['count']>=44
    if T in tape:
        est['training']=verify_learning()
        g3.update(kl_initial_zero=True,finite=True)
        post,second=exact_q(w,tape[T],ui,T);est['post_Q']=post
        g2.update({'post>=40':post['both']>=40,'loss<=1':pre['both']-post['both']<=1})
    if V in tape:
        claims={k:layout.take_claim(ui,t['tape']) for k,t in tape[V].items()}
        assert claims==read(D/'seals/postc-values.json')
        notes=read(D/'seals/postq-notes.json');cg={};valid={}
        for k,r in w.items():
            obj=notes[k]['kind']=='Reference'
            cv=[claims[jobs.cid(y,V)]['value']for y in r['candidates']] if obj else []
            cg[k]=obj and cv==[truth.claim(r['question'],y)[1]for y in r['candidates']]
            results[k]=dict(source=r['source'],family=r['family'],style=r['style'],base_reference=first[k],
                post_reference=second[k],C_both=cg[k],objective=obj)
        dual={k:t for k,t in w.items()if t['style'] in ('dual_front','dual_back')}
        c=source_counts(dual,cg)
        assert len(dual)==48 and c==read(D/'seals/check-postc.json')['both']==gates.bysrc(dual,cg)
        est['dual_both']=c;g2['dual_C>=22']=c>=22
    if U in tape:
        bb=jobs.load_inputs(U);v=read(D/'seals/postc-values.json')
        assert {k:z for group in jobs.reviews(ui,notes,v,True) for lane in group for k,z in lane.values()}==bb
        for k,r in w.items():
            side=[tape[U][jobs.bid(k,'native',j,U)]for j in (0,1)]
            def uv(x):return [t['u3']for t in x['scores']]if x['valid']else None
            d=layout.pair(*map(uv,side))
            ok=native.correct(d['gap'],r['winner'])
            if all(x['valid']for x in side):
                v=[v0['u3']for x in side for v0 in x['scalar']]
                cross=(v[0]-v[1]+v[3]-v[2])/2
                assert abs(cross-d['gap'])<1e-10
                if abs(cross)>1e-12:assert (cross*(1-2*r['winner'])>0)==ok
            else:assert not ok
            valid[k]=ok;results[k].update(gap=d['gap'],correct=ok,order=d['order'])
        est['e2e_both']=source_counts(w,valid);est['e2e_views']=sum(valid.values())
        assert gates.bysrc(w,valid)==est['e2e_both']
        g2['double_E2E>=39']=est['e2e_both']>=39
        assert g2==gates.g2(pre['both'],post['both'],c,est['e2e_both'])
        write(D/'analysis/decisions.json',results)
    gateset=dict(G1=g1,G2=g2,G3=g3)
    passed=len(tape)==6 and all(all(x.values())for x in gateset.values())
    failures=[f'{k}.{name}' for k,r in gateset.items()for name,b in r.items()if not b]
    assert (not passed)==bool(failures)
    if U not in tape:assert (D/'signals/stop.json').exists()
    r=dict(verification=True,tapes=counts,estimates=est,gates=gateset,failed=failures,eligible=passed,verified_utc=utc())
    if (D/'analysis/verified.json').exists():
        old=read(D/'analysis/verified.json')
        assert {**r,'verified_utc':old['verified_utc']}==old
    else:write(D/'analysis/verified.json',r)
    print(compact(gateset))
if __name__=='__main__':main()
