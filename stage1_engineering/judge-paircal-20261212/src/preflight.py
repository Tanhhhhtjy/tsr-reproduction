"""Numerical and post-microstep checks. Only sealed replay data is admitted at run time."""
from runtime import *
def select(active,fixed):
    # active: pair -> {kind, source, qsha, length, margins: {T1:[f,-r,Delta], T3:...}}
    hard(set(fixed)<=active.keys())
    def h(pid):return hh(('PairCal/numeric/20261212/'+pid).encode())
    qs={active[k]['qsha'] for k in fixed}
    sources={active[k]['source'] for k in fixed}
    ids=defaultdict(list)
    for k in sorted(active,key=h):
        v=active[k]
        if v['qsha'] in qs or v['source'] in sources:continue
        qs.add(v['qsha']);sources.add(v['source']);ids[v['kind']].append(k)
    result={'cal':[],'witness':[]};bins=[]
    for kind in ('human','program'):
        seq=sorted(ids[kind],key=lambda k:(active[k]['length'],h(k)))
        for j in range(4):
            section=seq[j*len(seq)//4:(j+1)*len(seq)//4];hard(len(section)>=40,'insufficient numerical stratum')
            section.sort(key=h)
            nw=max(8,len(section)//5)
            for name,panel,near,count in [('witness',section[:nw],1,8),('cal',section[nw:],4,32)]:
                rank=list(panel);picks=[]
                for tau in ('T1','T3'):
                    take=sorted(rank,key=lambda k:(min(map(abs,active[k]['margins'][tau])),h(k)))[:near]
                    picks+=take;rank=[k for k in rank if k not in take]
                longest=max(rank,key=lambda k:active[k]['length'])
                rank.remove(longest);picks+=[longest]+rank[:count-len(picks)-1]
                hard(len(picks)==count);result[name].extend(picks)
                bins.append(dict(kind=kind,quartile=j,name=name,n=len(picks),near_each_tau=near))
    hard(len(set(result['cal']+result['witness']))==320 and len(result['cal'])==256 and len(result['witness'])==64)
    return dict(**result,bins=bins)

def margins(two):
    hard(len(two)==2 and all(len(t)==2 for t in two))
    a,b=two
    f=a[0]-a[1]; rev=b[1]-b[0]
    return [f,rev,(f+rev)/2]

def verify_input(expected,actual):
    # Caller builds expected directly from sealed tape and layout; actual inside model wrapper.
    (x,m,p),loc=actual
    hard(layout_binding(x,m,p)==layout_binding(*expected[0]) and loc==expected[1],'wrong prefix, RoPE, mask or prediction offset')
    return True

def numerical(rows,limits=None):
    # One band for order-specific BT gaps pooled across orders and a separate band for debiased deltas.
    hard(len(rows)>0 and all(v['exact'] and v['bound'] for v in rows))
    hard(all(0<=v['max_dZ']<=.001 for v in rows),'mass mismatch')
    bounds={};stats={}
    for t in ('T1','T3'):
        a=np.array([margins(v[t]['incremental']) for v in rows])
        b=np.array([margins(v[t]['full']) for v in rows])
        hard(np.isfinite(a).all() and np.isfinite(b).all())
        diffs=np.abs(a-b)
        bound=[float(diffs[:,:2].max()),float(diffs[:,2].max())] if limits is None else limits[t]
        hard(len(bound)==2 and all(math.isfinite(v) and v>=0 for v in bound))
        bounds[t]=bound
        outside=np.abs(a)>[bound[0],bound[0],bound[1]]
        change=np.sign(a)!=np.sign(b)
        stats[t]=dict(outside=outside.sum(0).tolist(),flips_outside=(outside&change).sum(0).tolist(),inside=(~outside).sum(0).tolist(),flips_inside=(~outside&change).sum(0).tolist())
    return dict(limits=bounds,stats=stats,passed=not any(sum(s['flips_outside']) for s in stats.values()))

def gate_drift(metrics):
    hard(len(metrics)==64 and len({(r['id'],r['order']) for r in metrics})==64)
    lookup=defaultdict(dict)
    for r in metrics:lookup[r['id']][r['order']]=r
    hard(all(set(t)==set(ORDERS) for t in lookup.values()))
    hard(Counter(r['kind'] for r in metrics)=={'human':32,'program':32})
    means={kind:sum(r['length_delta'] for r in metrics if r['kind']==kind)/32 for kind in ('human','program')}
    edits=sum(r['kind']=='program' and r['edit']>.50 for r in metrics)
    lost=0
    for t in lookup.values():
        a,b=t['AB'],t['BA']
        hard(a['kind']==b['kind'] and a['winner']==b['winner'])
        if a['kind']=='program':
            ok=lambda k:int(not eligibility('program',a['winner'],a[k],b[k],a['gold'],a['foil']))
            lost+=ok('before')-ok('after')
    invalid=sum(v['after'] is None for v in metrics)
    return dict(invalid=invalid,large_edits=edits,net_compatible_loss=lost,mean_length_changes=means,
                passed=not (invalid or edits>=8 or lost>=2 or max(means.values())>8))


def calibrated_gate(calibrated,expected_seal,witness,negative):
    """No validation trajectory is used to choose the two temperature-specific bands."""
    hard(hashobj(calibrated)==expected_seal)
    hard(len(witness)==96 and len({r['key'] for r in witness})==96)
    hard(Counter((r['kind'],r['set']) for r in witness)=={(k,t):n for k in ('human','program') for t,n in [('fixed',16),('new',32)]})
    hard(set(negative)=={'late_token','wrong_mask','wrong_rope'})
    for group in negative.values():
        hard(len(group)==16 and {(v['kind'],v['bin'],v['mark']) for v in group}==
             {(k,j,x) for k in ('human','program') for j in range(4) for x in 'AB'})
        hard(all(v['reject_full'] and v['reject_incremental'] and v['native_row_changed'] for v in group))
    result=numerical(witness,calibrated)
    for kind in ('human','program'):
        part=numerical([r for r in witness if r['kind']==kind],calibrated)
        for t in ('T1','T3'):
            n=part['stats'][t]['outside']
            hard(sum(n[:2])>0 and n[2]>0,'unidentified order or debiased sign test')
    return result

def pre_cache_gate(train,before,after):
    binding=read(D/'inputs/closed-loop.json')
    training=sum(binding['steps'],[]);probe=binding['probe']
    hard(len(set(training+probe))==160 and set(train)=={(k,o) for k in training for o in ORDERS})
    hard(len(training)==128 and len(train)==256)
    if any(v is None for v in train.values()):
        return dict(passed=False,reason='invalid_early_training_order',bulk_allowed=False)
    out=loop_gate(before,after,probe)
    return dict(**out,bulk_allowed=out['passed'])
def loop_gate(before,after,probe):
    hard(len(probe)==len(set(probe))==32)
    def rates(d):
        hard(set(d)=={(k,o) for k in probe for o in ORDERS})
        valid=sum(x is not None for x in d.values())
        hard(all(len(x['digits'])==2 and all(type(v) is int and 0<=v<=5 for v in x['digits']) for x in d.values() if x is not None))
        ties=sum(x is not None and x['digits'][0]==x['digits'][1] for x in d.values())
        classes=Counter(pair(*[d[k,o]['u'] if d[k,o] else None for o in ORDERS])['order_class'] for k in probe)
        return dict(valid=valid,digit_ties=ties,same=classes['same'],order_counts=dict(classes))
    a,b=rates(before),rates(after)
    return dict(before=a,after=b,passed=a['valid']==b['valid']==64 and b['same']>=a['same'] and b['digit_ties']<=9)


