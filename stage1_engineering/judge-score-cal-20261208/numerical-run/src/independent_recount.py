"""Independent CPU rebuild using torch.softmax, archived tensors and actual receipts."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'numerical-reproducibility/src'))
DEST=Path(__file__).resolve().parents[1]/'checks'
from common import D,R,read,write,sha,utc,obj
from safetensors.torch import load_file
from collections import Counter
import numpy as np,torch,hashlib
torch.set_num_threads(1)
def proj(t):
    t=t.double();return [float(torch.dot(torch.softmax(t[15:21]/z,0),torch.arange(6,dtype=torch.double))) for z in [1,3]]+[float(t.softmax(0)[15:21].sum())]
def sign(x):return int(x>0)-int(x<0)
def verify_original():
    keys=read(R/'preflight/repeated64.json');refs=read(R/'checks/cache-rows.json')
    assert len(keys)==64
    bindings={}
    for k,v in keys.items():
        s=refs[k];q=R/'raw'/s['stage']/s['group']/k;qr=R/'raw'/('rerun-'+s['stage'])/s['group']/k
        orig,rep=[read(x/'receipt.json') for x in (q,qr)]
        assert orig==rep and obj(orig['record'])==v['original']==v['repeat']==s['receipt']
        assert sha(q/'score.safetensors')==sha(qr/'score.safetensors')==s['score_sha256']
        bindings[k]=dict(ids_mark_stop_layout_equal=True,score_file_sha=s['score_sha256'],original=str(q),repeat=str(qr))
    write(DEST/'old64-reverified.json',bindings);return set(keys)
old=verify_original()
execseal=read(D/'execution-seal.json')
assert all(sha(D/f)==h for f,h in execseal.items())
sel=read(D/'selection-seal.json')
assert all(sha(D/'checks'/f)==h for f,h in sel['files'].items())
assert all(sha(f)==h for f,h in read(D/'checks/sampling.json')['frozen_input_hashes'].items())
limits=read(D/'limits.json');assert sha(D/'limits.json')==read(D/'checks/limits-seal.json')['hash']
newpairs=[];by_stage={};ns=[];errors=[];maxd=0.
for stage,n in [('cal',512),('witness',128)]:
    base=D/'raw'/stage;rs=read(D/'checks'/f'{stage}-inputs.json');ps=read(D/'checks'/f'{stage}-pairs.json');logged=read(D/'checks'/f'{stage}-margins.json')
    assert len(rs)==n and len(ps)==n//2 and not set(rs)&old
    vals={};exact=0
    for k,r in rs.items():
        gold=load_file(r['ref'])['row'];full=load_file(str(base/(k+'-full.safetensors')))
        f=read(base/(k+'-full.json'));assert sha(base/(k+'-full.safetensors'))==f['row_file']
        b=f['bindings']['clean'];pos=len(r['x'])+r['j']-1
        assert b['binding']==r['full_binding'] and b['position']==pos
        vals[k]=[proj(gold),proj(full['clean'])]
        if abs(vals[k][0][2]-vals[k][1][2])>.001:errors.append([stage,'Z',k])
        if stage=='witness':
            ir=read(base/(k+'-inc.json'))
            it=load_file(str(base/(k+'-inc.safetensors'))) if ir['row_file'] else {}
            if ir['row_file']:assert sha(base/(k+'-inc.safetensors'))==ir['row_file']
            ok=('clean' in it and torch.equal(it['clean'],gold) and ir['token_ids']==r['ids'] and ir['mark']==r['j'] and ir['score_position']==pos and ir['layout']==r['physical'] and ir['stop']==r['stop'])
            if not ok:errors.append([stage,'hard',k])
            exact+=int(ok)
            for tag,a in ir['negative'].items():
                bf=f['bindings'][tag]
                actual=dict(type=tag,key=k,hard_reject=not torch.equal(it[tag],gold),inc_binding_reject=(a['binding']!=r['full_binding'] or a['position']!=pos),full_binding_reject=(bf['binding']!=r['full_binding'] or bf['position']!=pos))
                ns.append(actual)
                if not all(actual[x] for x in ('hard_reject','inc_binding_reject','full_binding_reject')):errors.append([stage,'negative',k,tag])
    ids=set(rs);src={p['source'] for p in ps if p['source']};qs={p['question'] for p in ps}
    newpairs.append((ids,src,qs))
    maxima=[0,0];inside=[0,0];outside=[0,0];flips=[0,0];above=[0,0];close_disagreements=[];streamcounts=Counter()
    for p,l in zip(ps,logged,strict=True):
        assert p['id']==l['id'];k,j=p['keys']
        for i in [0,1]:
            gc=vals[k][0][i]-vals[j][0][i];gf=vals[k][1][i]-vals[j][1][i];lim=limits['limits_T1_T3'][i]
            maxd=max(maxd,abs(gc-l['g_cache'][i]),abs(gf-l['g_full'][i]))
            assert abs(gc-l['g_cache'][i])<1e-12 and abs(gf-l['g_full'][i])<1e-12
            mismatch=sign(gc)!=sign(gf)
            if mismatch!=l['comparisons'][i]['flip']:close_disagreements.append([p['id'],i,gc,gf])
            near=abs(gc)<=lim;inside[i]+=near;outside[i]+=(not near);flips[i]+=mismatch;above[i]+=mismatch and not near
            streamcounts[p['stream'],i]+=not near
            maxima[i]=max(maxima[i],abs(gc-gf))
    if stage=='cal':assert np.allclose(maxima,limits['limits_T1_T3'],atol=1e-12,rtol=0)
    if stage=='witness' and (any(above) or min(streamcounts.values())<1):errors.append([stage,'cross_path'])
    by_stage[stage]=dict(n_dirs=n,n_pairs=n//2,torch_recount_inside=inside,torch_recount_outside=outside,torch_recount_flips=flips,torch_recount_protected_flips=above,torch_recount_max_gap_change=maxima,incr_equal=exact,float64_sign_convention_disagreements=close_disagreements)
assert all(not a&b for a,b in zip(*newpairs))
assert len(ns)==24 and len(set(a['key'] for a in ns))==8
l=read(D/'resource-ledger.json')
assert all(e['exit_code']==0 and not e['events'] for e in l)
assert max(e['end'] for e in l if e['mode'].startswith('cal'))<limits['utc']<min(e['begin'] for e in l if e['mode'].startswith('witness'))
s=read(D/'witness-results.json');cs=read(D/'cal-results.json')
clean_pass=not errors
assert clean_pass==(not s['errors'] and not cs['errors'])
diags=read(D.parent/'kernelcheck-diagnosis/checks/pair-signs.json')
legacy={}
for i,t in enumerate(('u1','u3')):
    rs=[r for r in diags if r['T']==t];assert len(rs)==32
    outside=[r for r in rs if abs(r['cache_slot0_minus_slot1'])>limits['limits_T1_T3'][i]]
    legacy[t]={'n':len(rs),'outside':len(outside),'inside':32-len(outside),'outside_sign_changes':sum(r['sign_mismatch'] for r in outside)}
write(DEST/'independent-numerical.json',dict(legacy32_descriptive_only=legacy,utc=utc(),old_hard=64,pinned_sources_match=True,groups_disjoint_by=['direction','program source','question hash'],numeric_limits_sealed_before_witness_leases=True,independent_recount=by_stage,max_difference_in_CPU_gap_formula=maxd,negative_counts=dict(Counter(v['type'] for v in ns)),independent_errors=errors,route='SUBMIT_FOR_USER_DECISION_ONLY' if clean_pass else 'DO_NOT_RECOMMEND_AMENDMENT',fit_allowed=False,gpu_hours=sum(e['card_seconds'] for e in l)/3600))
