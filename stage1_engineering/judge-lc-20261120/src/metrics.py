"""Fixed prompt-level endpoints, bootstrap, and decision for J1-LC."""
from collections import Counter
import math
from statistics import mean, median
import random
from functools import lru_cache

SEED=20261120
ARMS=('default','random','near')


def eq(a,b):
    return b>0 and 5*abs(a-b)<=b


def row_metrics(row,scored,weights):
    cs=row['candidates'];ids=[c['id'] for c in cs];sel=ids.index(scored['j1'])
    near=ids.index(row['near']);a=cs[sel]['text'];lens=[len(c['text']) for c in cs];n=len(cs)
    if len(weights)!=n or weights[sel]!=0 or not all(-1<=v<=1 for v in weights):raise ValueError('bad directional vector')
    eq_alt=[k for k in range(n) if k!=sel and eq(len(a),lens[k])]
    eq_different=[k for k in eq_alt if cs[k]['text'].strip()!=a.strip()]
    real=[k for k,c in enumerate(cs) if c['text'].strip()!=a.strip()]
    out=dict(row=row['row'],m=n,j1=scored['j1'],near=row['near'],default=row['default'],weights=weights,
        w_random=mean(weights),dl_random=len(a)-mean(lens),eq_random=mean(weights[k] for k in eq_alt) if eq_alt else None,
        eq_random_distinct_text=mean(weights[k] for k in eq_different) if eq_different else None,
        n_eq_alt=len(eq_alt),n_eq_different_text=len(eq_different),n_measured_slots=len(real),
        n_undecided_slots=sum(abs(weights[k])<.1 for k in real),
        selected_length=len(a),default_length=lens[0],near_length=lens[near],random_length=mean(lens),
        random_from_mf=mean(c['id'].startswith('Mf1/') for c in cs))
    for label,i in [('default',0),('near',near)]:
        out['w_'+label]=weights[i];out['dl_'+label]=len(a)-lens[i]
        out['eq_'+label]=weights[i] if eq(len(a),lens[i]) else None
    return out


@lru_cache(maxsize=24)
def bootstrap_indices(n):
    rng=random.Random(SEED)
    return [rng.choices(range(n),k=n) for _ in range(1000)]


def interval(xs):
    if not xs:return dict(n=0,mean=None,ci95=None),[]
    draws=[math.fsum(xs[i] for i in indices)/len(xs) for indices in bootstrap_indices(len(xs))]
    sorted_draws=sorted(draws)
    def pct(p):
        k=p*(len(draws)-1);i=int(k);return sorted_draws[i]+(k-i)*(sorted_draws[min(i+1,len(draws)-1)]-sorted_draws[i])
    return dict(n=len(xs),mean=mean(xs),ci95=[pct(.025),pct(.975)]),draws


def summarize(rows):
    keys=[f'{metric}_{arm}' for arm in ARMS for metric in ('w','dl','eq')]+['eq_random_distinct_text']
    table={};samples={}
    for k in keys:
        vals=[r[k] for r in rows if r[k] is not None]
        table[k],samples[k]=interval(vals)
    decisions={}
    for arm in ARMS:
        w=table['w_'+arm];dl=table['dl_'+arm];e=table['eq_'+arm]
        flags={'positive_lower_ci':w['ci95'][0]>0}
        if arm!='near':
            flags.update(minimum_effect=w['mean']>=.08,length_within_100=abs(dl['mean'])<=100,
                         equal_length_nonempty=e['n']>0,equal_length_positive=bool(e['n'] and e['mean']>0))
        if all(flags.values()):status='通过'
        elif arm!='near' and not flags['length_within_100']:status='未通过：长度超带'
        elif w['ci95'][1]<(.08 if arm!='near' else 0):status='未达到预定收益'
        elif arm!='near' and e['n'] and e['ci95'][1]<=0:status='未通过：等长方向非正'
        else:status='未决'
        decisions[arm]=dict(status=status,criteria=flags)
    allpass=all(x['status']=='通过' for x in decisions.values())
    unresolved=all(x['status'] in ('通过','未决') for x in decisions.values())
    status='通过' if allpass else '未决，不晋级' if unresolved else '未通过，不晋级'
    return table,samples,dict(status=status,advance=allpass,by_arm=decisions)


def diagnostics(rows,scores):
    entries=[e for d in scores.values() for e in d['entries']]
    z=[e['Z'] for e in entries];n=len(rows)
    def arm_stats(arm):
        if arm=='random':
            return dict(replaced=mean(1-1/r['m'] for r in rows),mf1=mean(r['random_from_mf'] for r in rows),
                mean_characters=mean(r['random_length'] for r in rows))
        return dict(replaced=mean(r[arm]!=r['default'] for r in rows),mf1=mean(r[arm].startswith('Mf1/') for r in rows),
            mean_characters=mean(r[{'j1':'selected_length','near':'near_length','default':'default_length'}[arm]] for r in rows))
    def strata(rs):
        return dict(n=len(rs),net={a:mean(r['w_'+a] for r in rs) for a in ARMS} if rs else {})
    groups={}
    for name,fn in [('Mf1',lambda r:r['j1'].startswith('Mf1/')),('M1',lambda r:r['j1'].startswith('M1/')),
        ('singleton',lambda r:r['m']==1),('nondegenerate',lambda r:r['m']>1),
        ('within_20pct_of_default',lambda r:r['eq_default'] is not None),('shorter_by_over_20pct',lambda r:r['eq_default'] is None)]:
        groups[name]=strata([r for r in rows if fn(r)])
    measured=sum(r['n_measured_slots'] for r in rows);undecided=sum(r['n_undecided_slots'] for r in rows)
    return dict(n_rows=n,n_slots=len(entries),fixed_retained=3903,R_keep=3903/5000,Z_min=min(z),Z_mean=mean(z),Z_median=median(z),
        Z_below_half=sum(v<=.5 for v in z),locked5=mean(e['prob'][4]>.99 for e in entries),mean_entropy=mean(e['entropy'] for e in entries),
        tied_max=mean(sum(e['expected']==max(x['expected'] for x in d['entries']) for e in d['entries'])>1 for d in scores.values()),
        j1_near_agreement=mean(r['j1']==r['near'] for r in rows),nondeg_agreement=mean(r['j1']==r['near'] for r in rows if r['m']>1),
        pool_histogram=dict(sorted(Counter(r['m'] for r in rows).items())),mean_pool=mean(r['m'] for r in rows),
        by_arm={a:arm_stats(a) for a in ('default','random','near','j1')},strata=groups,
        candidate_readout_by_source={source:dict(n=len(group),mean_expected=mean(e['expected'] for e in group),mean_Z=mean(e['Z'] for e in group))
            for source in ('M1','Mf1') if (group:=[e for e in entries if e['id'].split('/')[0]==source])},
        external_undecided_measured_slots=dict(n=measured,count=undecided,rate=undecided/measured if measured else None))
