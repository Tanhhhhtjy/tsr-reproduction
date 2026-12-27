"""Pre-fit diagnostic after a disposable 64-step update. The formal seed state never changes."""
import math
from core import *
def edit_ratio(a,b):
    # Levenshtein distance on native tokens, normalized in [0,1].
    prev=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):row.append(min(row[-1]+1,prev[j]+1,prev[j-1]+int(x!=y)))
        prev=row
    return prev[-1]/max(1,len(a),len(b))

def decide(metrics,already_split=False):
    reasons=dict(score_format=metrics['valid']<64,program_text=metrics['large_program_edits']>=8,
                 program_verdict=metrics['base_compatible']-metrics['online_compatible']>=4,
                 length=any(x>8 for x in metrics['mean_length_changes'].values()))
    route=('STOP_D0_ZERO_FIT' if already_split else 'RECHECK_SPLIT_FROM_ZERO') if any(reasons.values()) else (
        'ALLOW_FROM_ZERO_SPLIT' if already_split else 'ALLOW_FROM_ZERO_ORIGINAL')
    return dict(reasons=reasons,route=route)

def measure(pairs,base,live,decode,already_split=False):
    # Each input keyed entry carries generated ids, stop reason and online utility at the actual mark.
    # The caller also supplies the updated model u3 on the *original* prefix separately.
    keys=[k for p in pairs for k in p['keys']]
    if len(set(keys))!=64 or set(keys)!=set(base) or set(keys)!=set(live) or Counter(p['kind'] for p in pairs)!=dict(human=16,program=16):
        raise ValueError('drift witness incomplete')
    if Counter(p['style'] for p in pairs if p['kind']=='program')!={s:4 for s in ('short','dual_front','dual_back','natural_cot')}:
        raise ValueError('drift style balance')
    rows=[];pair_signs=[];delta={'human':[],'program':[]}
    for pair in pairs:
        kind=pair['kind'];cached_u=[];online_u=[]
        for slot,k in enumerate(pair['keys']):
            o,n=base[k],live[k]
            # caller binds receipts/temporary step before handing them to this reducer
            pre=spans(o['ids'],o['stop'],decode);now=spans(n['ids'],n['stop'],decode)
            if pre['mark'] is None or not pre['body_end']:raise ValueError('unusable frozen baseline witness: stop D0, no refill')
            if (now['mark'] is None)!=(n['online_u3'] is None):raise ValueError('unbound online score')
            if not math.isfinite(n['updated_on_cached_u3']) or not 0<=n['updated_on_cached_u3']<=5:raise ValueError('bad fixed-prefix utility')
            if n['online_u3'] is not None and not 0<=n['online_u3']<=5:raise ValueError('bad online utility')
            online_u.append(n['online_u3']);cached_u.append(n['updated_on_cached_u3'])
            change=len(n['ids'])-len(o['ids']);delta[kind].append(change)
            v=dict(key=k,kind=kind,valid=now['mark'] is not None,length_change=change,u3_fixed=cached_u[-1],u3_online=online_u[-1])
            if kind=='program':
                correct=slot==pair['winner_slot']
                def compatible(s):
                    d=s['score']
                    return d is not None and (d>=2 if correct else d<=2) and not semantic(s['body'],str(pair['gold']),str(pair['foil']))['true_veto' if correct else 'false_veto']
                v.update(base_ok=compatible(pre),online_ok=compatible(now),edit=None if not v['valid'] else edit_ratio(o['ids'][:pre['body_end']],n['ids'][:now['body_end']]))
            rows.append(v)
        sign=lambda u:int(u[0]>u[1])-int(u[0]<u[1])
        comparable=None not in online_u and sign(cached_u)!=0 and sign(online_u)!=0
        pair_signs.append(dict(kind=kind,keys=pair['keys'],comparable=comparable,agree=comparable and sign(cached_u)==sign(online_u)))
    p=[r for r in rows if r['kind']=='program'];e=[r['edit'] for r in p if r['edit'] is not None]
    m=dict(valid=sum(r['valid'] for r in rows),mean_length_changes={k:float(np.mean(x)) for k,x in delta.items()},
           edit_median=float(np.median(e)) if e else None,edit_p90=float(np.quantile(e,.90)) if e else None,
           large_program_edits=sum(v>.50 for v in e),base_compatible=sum(r['base_ok'] for r in p),online_compatible=sum(r['online_ok'] for r in p),
           comparable_pairs=sum(r['comparable'] for r in pair_signs),agreeing_pairs=sum(r['agree'] for r in pair_signs))
    return dict(metrics=m,decision=decide(m,already_split),directions=rows,pairs=pair_signs)

def fallback_anchors(pairs,retained,program,witness):
    # Body-only training anchors from compatible complete views. Never use these on the drift panel.
    cells={};seen=set()
    for p in pairs:
        if p['id'] not in retained:continue
        for slot,k in enumerate(p['keys']):
            if k in seen:raise ValueError('duplicate program key')
            seen.add(k)
            if k not in witness and program[k]['record']['coords']['body_end']:
                cells.setdefault((p['family'],p['style'],slot==p['winner_slot']),[]).append(k)
    for v in cells.values():v.sort(key=lambda k:hashlib.sha256(('ScoreCal/program-body-anchor/'+k).encode()).digest())
    chosen=[];depth=0
    while len(chosen)<48:
        available=[cells[c][depth] for c in sorted(cells) if len(cells[c])>depth]
        if not available:raise ValueError('split branch cannot supply 48 program anchors')
        chosen.extend(available[:48-len(chosen)]);depth+=1
    return chosen
