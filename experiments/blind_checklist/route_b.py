"""Candidate-blind, pair-only endpoints. Order 0 is the original first candidate.
No model calls. Inputs have already passed the historical safety and binding checks.
"""
from collections import Counter, defaultdict
import math
import numpy as np

from analyse import byorder, changes, vote_stats
from native import correct, group_stats, pool_group

PANELS = ('closed', 'public', 'anchor', 'pool', 'diverse')


def check(ok, message="artifact mismatch"):
    if not ok:
        raise ValueError(message)


def pair_row(ab, ba):
    """Return both orientations in canonical signs, plus the unbiased score."""
    if ab is None or ba is None:
        return dict(delta=None, f=None, r=None, order="invalid")
    f, r = ab[0] - ab[1], ba[1] - ba[0]
    cls = "tie" if f == 0 or r == 0 else ("same" if (f > 0) == (r > 0) else "opposite")
    return dict(delta=(f+r)/2, f=f, r=r, order=cls)


def oriented(readings, cases, field):
    check(field in ('u3','u1','digit'))
    def side(k):
        vals = readings[k]['scores']
        return [v[field] for v in vals] if vals else None
    return {i: pair_row(side('B-'+i+'-AB'), side('B-'+i+'-BA')) for i in cases}


def describe(vals):
    a = [abs(v) for v in vals if v is not None]
    return dict(n=len(vals), complete=len(a), exact_tie=a.count(0),
                wide=sum(y >= .30 for y in a),
                mean_abs=math.fsum(a)/len(a) if a else None,
                p10_p50_p90=np.quantile(a, [.1,.5,.9]).tolist() if a else None)


def summarize_set(keys, rows, labels, paired, truth):
    out = describe([rows[i]['delta'] for i in keys])
    if paired:
        b = [dict(B=rows[i]['delta'], f=rows[i]['f'], order=rows[i]['order']) for i in keys]
        out.update(byorder(b))
        check(out['complete'] + out['invalid'] == len(keys))
        check(out['same'] + out['opposite'] + out['tie'] == out['complete'])
        # Mean of signed differences in the displayed slot frame.
        biases = [(rows[i]['f']-rows[i]['r'])/2 for i in keys if rows[i]['delta'] is not None]
        out['mean_slot_bias'] = math.fsum(biases)/len(biases) if biases else None
    if truth:
        wins = [correct(rows[i]['delta'], labels[i]['winner']) for i in keys]
        out['correct'] = sum(wins)
        if paired:
            for direction in ['same','opposite','tie','invalid']:
                out[direction+'_correct'] = sum(w and rows[i]['order']==direction for i,w in zip(keys,wins))
            out['both_orders_right'] = sum(
                all(correct(rows[i][side], labels[i]['winner']) for side in ['f','r']) for i in keys)
            out['both_orders_wrong'] = out['same'] - out['both_orders_right']
            out['strict_raw_hits_complete_pairs'] = sum(
                correct(rows[i][side], labels[i]['winner']) for i in keys for side in ['f','r'])
    return out


def review_pool(candidates, cases, rows, paired):
    contents = defaultdict(dict)
    for v in candidates.values():
        if v['panel']=='pool':
            contents[v['group']][v['slot']] = v['text']
    check(len(contents)==15)
    groups = {}
    for g, c in contents.items():
        check(set(c)==set(range(7)))
        # Group functions require equality of strip_sha, no lexical feature is used.
        slots = [dict(chars=len(c[i]), nonblank=bool(c[i].strip()), strip_sha=c[i].strip()) for i in range(7)]
        sub = {tuple(k['slots']): rows[i] for i,k in cases.items() if k['panel']=='pool' and k['group']==g}
        check(len(sub)==21)
        edges = {k:v['delta'] for k,v in sub.items()}
        stats = group_stats(edges, slots)
        stats['feasible'] = any(t['nonblank'] and t['chars']<=2500 for t in slots)
        if not paired:
            vals = [None]*7
            for ij,v in sub.items():
                for slot,val in zip(ij,v['values']):
                    check(vals[slot] is None or vals[slot]==val)
                    vals[slot] = val
            stats['absolute'] = pool_group(slots,vals)
            stats['above490'] = sum(t is not None and t>=4.90 for t in vals)
        groups[g] = stats
    feasible = [g for g,t in groups.items() if t['feasible']]
    check(len(feasible)==10)
    summary = {}
    for name,ids in [('all',list(groups)),('feasible',feasible)]:
        v = [groups[g] for g in ids]
        tab = dict(n=len(v), complete=sum(u['complete'] for u in v),
                   dual=sum(u['both_wide'] for u in v), legal_global=sum(u['legal'] for u in v),
                   wide_global=sum(u['wide'] for u in v),
                   spread=sum((u['spread'] or 0)>=.30 for u in v))
        if not paired:
            tab.update(legacy_wide=sum(u['absolute']['wide'] for u in v),
                       legacy_legal=sum(u['absolute']['pair'] is not None for u in v),
                       above490=sum(u['above490'] for u in v))
        summary[name]=tab
    return summary,groups


def endpoints(rows, cases, candidates, labels, votes, paired=True):
    result, flags = {}, {}
    for kind in PANELS:
        ids = [i for i,v in cases.items() if v['panel']==kind]
        if not paired and kind=='diverse':
            check(not set(ids).intersection(rows))
            result[kind]=None
            continue
        known = kind in ('closed','public','anchor')
        stats = summarize_set(ids,rows,labels,paired,known)
        result[kind] = stats
        if known:
            flags[kind] = {i:correct(rows[i]['delta'], labels[i]['winner']) for i in ids}
        if kind=='closed':
            per = defaultdict(list)
            for i in ids:
                per[labels[i]['source']].append(flags[kind][i])
            check(len(per)==192 and all(len(v)==2 for v in per.values()))
            flags['sources']={k:all(x) for k,x in per.items()}
            stats.update(both=sum(flags['sources'].values()),
                         exactly_one=sum(sum(x)==1 for x in per.values()),
                         neither=sum(sum(x)==0 for x in per.values()))
            stats['family']={}
            for f in sorted({labels[i]['family'] for i in ids}):
                sub=[i for i in ids if labels[i]['family']==f]
                unique={labels[i]['source'] for i in sub}
                stats['family'][f]=dict(n=len(unique),correct=sum(flags[kind][i] for i in sub),
                                        both=sum(flags['sources'][j] for j in unique))
        if kind=='public':
            stats['slices']={k:summarize_set([i for i in ids if labels[i][k]],rows,labels,paired,True)
                             for k in ['short','near','long']}
            check([stats['slices'][k]['n'] for k in ['short','near','long']]==[107,69,165])
        if kind=='diverse':
            stats['different_temperature'] = summarize_set(
                [i for i in ids if cases[i]['slots']!=[1,2]],rows,labels,True,False)
            check(stats['different_temperature']['n']==169)
        if kind=='pool':
            stats['groups'],groups=review_pool(candidates,cases,rows,paired)
        if not known:
            stats['consensus']={}
            for cat in (['pool','supplement'] if kind=='pool' else ['diverse']):
                entries=[(i,votes[i]['votes'])for i in ids if votes.get(i,{}).get('set')==cat]
                stats['consensus'][cat]=vote_stats([(rows[i]['delta'],v)for i,v in entries])
                flags[cat]={i:rows[i]['delta'] is not None and rows[i]['delta']*v[0]>0
                            for i,v in entries if v[0]==v[1]!=0}
                if paired:
                    counts=Counter(rows[i]['order'] for i in flags[cat])
                    hits=Counter(rows[i]['order'] for i,w in flags[cat].items() if w)
                    stats['consensus'][cat].update(orders=dict(counts),hits_by_order=dict(hits))
    return result,flags,groups


def cluster_difference(triples, draws=10000, seed=20261228):
    """Paired micro-average difference with the original clusters resampled jointly."""
    group=defaultdict(list)
    for name,prev,new in triples:
        group[name].append(int(new)-int(prev))
    check(group)
    values = [group[k] for k in sorted(group)]
    grid = np.asarray([[sum(v),len(v)] for v in values],dtype=np.int64)
    n = len(grid)
    rng = np.random.Generator(np.random.PCG64(seed))
    ix = rng.integers(0,n,size=(draws,n))
    boot = grid[ix].sum(axis=1)
    ratio = boot[:,0]/boot[:,1]
    return dict(clusters=n,ci95=np.quantile(ratio,[.025,.975]).tolist(),
                delta=float(grid[:,0].sum()/grid[:,1].sum()),seed=seed,draws=draws)


def transitions(old_flags,new_flags,cases):
    out={}
    for item,old in old_flags.items():
        if item=='anchor':continue
        new=new_flags[item]
        check(set(old)==set(new))
        def cluster(i):
            return i if item=='sources' else cases[i]['qid']
        # Neither repeated views nor multiple pairs on a question are independent trials.
        if item=='closed':continue
        obs=[(cluster(i),old[i],new[i]) for i in sorted(old)]
        tab=changes([(x,y) for _,x,y in obs])
        if item not in ('sources','public'):
            tab.pop('paired_exact_two_sided')
        out[item]=dict(**tab,**cluster_difference(obs))
    return out
