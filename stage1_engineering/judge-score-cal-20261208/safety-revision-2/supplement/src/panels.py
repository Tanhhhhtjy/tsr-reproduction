from base import *
from fractions import Fraction
from math import ceil
import ast,collections
import numpy as np
from safetensors import safe_open
def original_functions():
    p=V/'src/rules.py';tree=ast.parse(p.read_text());env={'np':np}
    exec(compile(ast.Module(body=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in ('pool_group','utility')],type_ignores=[]),str(p),'exec'),env)
    return env['pool_group'],env['utility']
group_metric,utility=original_functions()
def prop(old,den,newden):return dict(original_min=old,original_den=den,safe_min=ceil(Fraction(old*newden,den)),safe_den=newden)
def make_gates(pub,pool,pg):
    pubabs=pg['public']['absolute'];den=pg['public']['den']
    val=sum(any(s['nonblank'] and s['chars']<=2500 for s in g['slots']) for g in pool)
    curr=[4,sum(r['short'] for r in pub),sum(r['near'] for r in pub),sum(not r['short'] for r in pub),len(pub)]
    gates={key:prop(pubabs[key],d,n) for key,d,n in zip(['mech','short','near','long','strict'],den,curr)}
    gates.update(valid=prop(pg['public']['valid_directions'][0],2*den[-1],2*len(pub)),anchor_valid=prop(pg['public']['valid_directions'][1],8,8))
    g=pg['pool'];ng=len(pool)
    pooled=dict(valid=prop(g['valid_min'],g['n'],7*ng),each=prop(g['each_group_min'],7,7),legal=prop(g['legal_feasible_min'],g['feasible_den'],val),
        legal_wide=prop(g['legal_wide_feasible_min'],g['feasible_den'],val),unfiltered_wide=prop(g['unfiltered_wide_min'],g['unfiltered_wide_den'],ng))
    return {'public':gates,'pool':pooled}
def counts(rows,scores,tau):
    vals={};good=unequal=0;zs=[]
    for r in rows:
        u,v=[scores[k][0 if tau==1 else 1] for k in r['keys']];winner=r.get('winner',r.get('winner_slot'))
        nz=u is not None and v is not None and u!=v
        w=nz and ((u>v)==(winner==0));vals[r['id']]=[bool(w),bool(nz)];good+=w;unequal+=nz
        zs.extend(scores[k][2] for k in r['keys'] if scores[k][2] is not None)
    n=lambda key:sum(vals[r['id']][0] for r in rows if r.get(key))
    return dict(n=len(rows),correct=good,strict=unequal,short=n('short'),near=n('near'),long=good-n('short'),valid=len(zs),min_Z=min(zs),mean_Z=float(np.mean(zs)),by_id=vals)
def main():
    check_parent();t=get(P/'truth.json');mask=get(V2/'checks/panels.json');public_ids=set(mask['public']['ids']);drop=set(get(V2/'exclusions.json')['excluded_units'])
    pub=[r for r in t['public'] if r['id'] in public_ids];ps=[g for g in t['pool'] if 'pool/'+g['id'] not in drop]
    anchor=[r for r in get(P.parent/'truth.json') if r['group']=='anchor'];assert len(anchor)==4 and all('anchor/'+r['id'] not in drop for r in anchor)
    assert len(pub)==272 and len(ps)==15
    gs=make_gates(pub,ps,get(BASE/'protocol.json')['gates']);write('gates.json',gs)
    bound=get(V/'checks/public-control-scales.json');rd=get(P/'readouts.json');hdr=get(P/'raw-hashes.json');anch=get(ROOT/'analysis/judge-verify-then-score-20261206/supplement-utilities.json')
    native={arm:{} for arm in ['raw_D','Cal_D','raw_verify']};audit={};byid={r['id']:r for r in pub+anchor}
    defs={}
    for a in pub+anchor:
        for j,k in enumerate(a['keys']):defs[k]=(a['id'],j,'public' if a['id'] in public_ids else 'anchor')
    for g in ps:
        for j,s in enumerate(g['slots']):defs[s['key']]=(g['id'],j,'pool')
    for k,(gid,j,panel) in defs.items():
        for arm in native:
            if arm=='Cal_D' and panel=='pool':continue
            verify=arm=='raw_verify'
            if verify:path=(P.parent if panel=='anchor' else P)/'raw'/k
            elif arm=='raw_D':path=S/f'raw/Qwen/unique/{gid}/D{j}'
            else:path=CAL/f'raw/public/unique/{k}'
            rc=path/'receipt.json';r=get(rc);raw=path/'logits.safetensors';rh=sha(rc);lh=r.get('logits_sha256',r.get('raw_sha256'))
            if verify:
                ix=(anch[k]['first_j'] if panel=='anchor' else rd[k]['at'])
                if panel!='anchor':assert hdr[k]['receipt']==rh and hdr[k]['logits']==lh
                assert r['key']==k
            elif arm=='raw_D':
                assert (r['id'],r['slot'])==(gid,j);ix=r['score_positions'][0]['position'] if r['score_positions'] else None
            else:
                assert r['key']==k;ix=r['mark']['index'] if r['mark'] else None
            if not verify and panel=='public':assert [rh,lh]==bound['receipts'][('raw' if arm=='raw_D' else 'cal')+'/'+k]
            if ix is None:nums=[None,None,None]
            else:
                with safe_open(raw,framework='pt',device='cpu') as sf:
                    if verify:row=sf.get_slice('logits')[ix:ix+1].float().numpy()[0]
                    else:row=sf.get_tensor('score_'+str(ix)).float().numpy()
                assert row.shape==(152064,)
                u,z=utility(row,1);v,_=utility(row,3);nums=[u,v,z]
                if verify:
                    expected=anch[k]['uf'] if panel=='anchor' else rd[k]['u'];assert abs(u-expected)<2e-12
                elif panel=='public':assert abs(u-byid[gid]['raw' if arm=='raw_D' else 'cal'][j])<2e-12
            native[arm][k]=nums;audit[arm+'/'+k]={'rc':rh,'archived_tensor_sha256':lh,'position':ix,'score_triplet_sha256':digest(nums)}
    results={};groups={}
    for arm,values in native.items():
        pubr={};poolr={}
        for tau in [1,3]:
            col=str(tau);x=counts(pub,values,tau);w=counts(anchor,values,tau)
            if arm!='raw_verify':
                prev=bound['results']['raw' if arm=='raw_D' else 'cal']['paired_flags_tau1_tau3']
                assert all(pair[0]==prev[i][0 if tau==1 else 1] for i,pair in x['by_id'].items())
            pubr[col]={'counts':{k:v for k,v in x.items() if k!='by_id'},'anchors':{k:w[k] for k in ['n','correct','valid','min_Z','mean_Z']},'per_pair':x['by_id'],'per_anchor':w['by_id']}
            if arm=='Cal_D':continue
            details={}
            for g in ps:
                us=[values[s['key']][0 if tau==1 else 1] for s in g['slots']]
                details[g['id']]=dict(group_metric(g['slots'],us),valid=sum(s['nonblank'] and u is not None for s,u in zip(g['slots'],us)))
            zs=[values[s['key']][2] for g in ps for s in g['slots'] if values[s['key']][2] is not None]
            poolr[col]=dict(valid=sum(v['valid'] for v in details.values()),min_per_group=min(v['valid'] for v in details.values()),legal=sum(v['pair'] is not None for v in details.values()),legal_wide=sum(v['wide'] for v in details.values()),legal_wide010=sum(v['wide_010'] for v in details.values()),unfiltered_wide=sum(v['spread'] is not None and v['spread']>=.30 for v in details.values()),unfiltered_wide010=sum(v['spread'] is not None and v['spread']>=.10 for v in details.values()),min_Z=min(zs),mean_Z=float(np.mean(zs)),per_group=details)
        results[arm]={'public':pubr,'pool':poolr or dict(status='UNMEASURED',source_route=get(CAL/'summary.json')['route'])}
    write('control-rows.json',results);write('checks/control-bindings.json',audit)
    write('cohorts.json',dict(public_ids=sorted(public_ids),pool_ids=[g['id'] for g in ps],feasible_pool_ids=[g['id'] for g in ps if any(s['nonblank'] and s['chars']<=2500 for s in g['slots'])],anchor_ids=[r['id'] for r in anchor],checksums=pins([P/'truth.json',P/'readouts.json',V/'checks/public-control-scales.json',P/'raw-hashes.json',CAL/'summary.json'])))
if __name__=='__main__':main()
