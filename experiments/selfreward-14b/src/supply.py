"""Rebuild both tournaments, integer selections, subsets, and optimizer blocks.
The public input has an opaque row number and six slots. The seed permutation
is an input because computing it from raw text would require private inputs.
"""
from collections import Counter
from pathlib import Path
import json
import random

ROOT = Path(__file__).resolve().parents[1]
def read(group, filename):
    path = ROOT / group / 'inputs' / filename
    if filename.endswith('jsonl'):
        return [json.loads(row) for row in path.read_text().splitlines()]
    return json.loads(path.read_bytes())

def tournament(rank, events):
    """The losers of round 1 seed the lower bracket. In that bracket losers advance."""
    duels = {(i,j):(ab,ba) for i,j,ab,ba in events}
    assert len(duels) == len(events)
    log = {}
    def visit(i, j, wave):
        ab, ba = duels.pop((i,j))
        assert all(v is None or -5 <= v <= 5 for v in (ab,ba))
        delta = ((ab-ba)/2 if None not in (ab,ba) else
                 -ba if ab is None and ba is not None else ab)
        key = tuple(sorted((i,j)))
        assert key not in log
        log[key] = (i,j,ab,ba,delta,wave)
        return delta > 0 if delta else rank.index(i) < rank.index(j)
    def round_(r, wave, take_best):
        advance, second = [], []
        for i,j in zip(r[::2],r[1::2]):
            hi,lo = (i,j) if visit(i,j,wave) else (j,i)
            advance.append(hi if take_best else lo)
            second.append(lo)
        return advance + (r[-1:] if len(r)%2 else []), second
    if len(rank)<2:
        assert not duels
        return None,log
    top,low = rank,[]
    for wave in (1,2,3):
        top,lost = round_(top,wave,True)
        low = lost if wave==1 else round_(low,wave,False)[0]
    (p,), (n,) = top,low
    key = tuple(sorted((p,n)))
    if key not in log:
        visit(p,n,4)
    assert not duels
    i,j,a,b,d,_ = log[key]
    agree = a is not None and b is not None and a*b < 0
    return (p,n,agree,d if i==p or d is None else -d),log

def second(result, slots, cap):
    if result is None:
        return 'too_few'
    hi,lo,agree,d = result
    if not agree:
        return 'order_invalid_or_not_agree'
    if d < .3:
        return 'gap'
    a,b = slots[hi],slots[lo]
    if cap and a[0] > 2350:
        return 'cap'
    if abs(a[0]-b[0]) > 300:
        return 'length'
    if a[2] & ~b[2]:
        return 'new_tail'
    return 'keep'

def subset(full, group, old):
    perm = read(group,'presample-order.json')
    assert sorted(perm)==sorted(full)
    sample = perm[:len(old)]
    fill = iter(i for i in sample if i not in old)
    order = [i if i in sample else next(fill) for i in old]
    assert next(fill,None) is None and sorted(order)==sorted(sample)
    return {k:full[k] for k in order}

def blocks(table,group,k,raw):
    slots = read(group, f'slots-{k}.jsonl')
    rebuilt = [[i,p,n,raw[i][1],raw[i][2][p][3],raw[i][2][n][3]] for i,(p,n) in table.items()]
    assert rebuilt == slots
    plans = read(group, f'schedule-{k}.json')
    for seed in (42,43):
        ix = list(range(len(slots)))
        random.Random(seed).shuffle(ix)
        assert plans[str(seed)] == [ix[i:i+8] for i in range(0,len(ix),8)]
    return dict(pairs=len(slots), steps=len(plans['42']), tail=len(plans['42'][-1]),
                max_width=max(w+max(a,b) for _,_,_,w,a,b in slots),
                target_lengths=sum(a+b for _,_,_,_,a,b in slots))

def triples(*a):
    return {(i,p,n) for s in a for i,(p,n) in s.items()}

def overlap(left,right):
    common = left.keys() & right.keys()
    return dict(common=len(common),same_pair=sum(left[k]==right[k] for k in common),
                same_chosen=sum(left[k][0]==right[k][0] for k in common),
                same_rejected=sum(left[k][1]==right[k][1] for k in common),
                reversed=sum(left[k]==right[k][::-1] for k in common),
                disjoint=sum(not set(left[k]) & set(right[k]) for k in common))

def rebuild():
    raw = read('main','supply.jsonl')
    edges = [read(g,'duels.jsonl') for g in ('main','poolcap')]
    assert len(raw)==len(edges[0])==len(edges[1])==768
    orig,blind,integer,full = {},{},{},{}
    flow = [Counter(),Counter()]
    a1_flow = [Counter(),Counter()]
    cap_hist=Counter()
    reasons, expanded, size = Counter(),Counter(),Counter()
    waves = [Counter() for _ in range(4)]
    comparable = capped = ties = 0
    complete, strata, hist = Counter(), {}, Counter()
    for i,(qid,plen,slots,rank) in enumerate(raw):
        assert qid==i and 0<plen and len(slots)==6
        good = []
        for j,z in enumerate(slots):
            if isinstance(z,str):
                assert z in {'risk','cap','duplicate'}
                reasons[z]+=1
                continue
            good.append(j)
            chars,points,mask,words=z
            assert chars>0 and 0<=mask<32 and 0<words<=1024
            assert points in (1,2,3,4,5,None)
            reasons['keep']+=1
            reasons['score_valid' if points else 'score_missing']+=1
        assert sorted(rank)==good
        valid = [k for k in good if slots[k][1] is not None]
        score = lambda k:slots[k][1]
        comparable += len(valid)>=2
        if len(valid)>1 and all(score(k)==5 for k in valid):
            hist['flat_five']+=1
        for dest,positive in ((orig,[j for j in valid if slots[j][0]<=2500]),(integer,valid)):
            reason='no_eligible_positive' if not positive else 'no_strict_gap'
            if positive:
                p,n = max(positive,key=score),min(valid,key=score)
                if score(p)>score(n):
                    dest[i]=(p,n)
                    reason="keep"
                    if dest is integer:
                        hist['gap_'+str(score(p)-score(n))]+=1
                        ties += sum(score(x)==score(p) for x in positive)>1
            a1_flow[int(dest is integer)][reason]+=1
        old = [j for j in rank if slots[j][0]<=2500]
        cap_hist[len(old)]+=1
        capped += len(old)
        for arm,(sel,dest) in enumerate(((old,blind),(rank,full))):
            key,events = edges[arm][i]
            assert key==i
            result,game=tournament(sel,events)
            why=second(result,slots,arm==0)
            flow[arm][why]+=1
            if why=='keep':
                dest[i]=result[:2]
                complete[str(arm)] += all(None not in z[2:4] for z in game.values())
            if arm==0:
                prev=game
            else:
                for key,(a,b,x,y,_,round_no) in game.items():
                    w=waves[round_no-1]
                    hit=key in prev
                    w['reuse' if hit else 'new']+=1
                    if hit:
                        s,t,ab,ba,_,_=prev[key]
                        w['swapped']+=s!=a
                        assert (x,y)==((ab,ba) if s==a else (ba,ab))
                    w['missing_old' if hit else 'missing_new']+=(x,y).count(None)
        if len(rank)<2:
            kind='too_few'
        elif old==rank:
            kind='unchanged'
            if blind.get(i)!=full.get(i):
                assert i not in blind and slots[full[i][0]][0] > 2350
        elif len(old)>=2:
            kind='expanded'
        else:
            kind='newly_eligible'
        r=strata.setdefault(kind,Counter())
        r['old']+=i in blind
        r['same_pair']+=i in blind and blind[i]==full.get(i)
        r['overlap']+=i in blind and i in full
        r['natural_'+why]+=1
        expanded[kind]+=1
        expanded[kind+'_keep']+=i in full
        size[len(good)]+=1
    assert comparable==680 and capped==1989 and ties==283
    assert reasons==dict(keep=3538,risk=937,cap=121,duplicate=12,score_valid=3415,score_missing=123)
    assert expanded['unchanged']==265 and expanded['unchanged_keep']==104
    assert strata['unchanged']['same_pair']==103
    assert hist['flat_five']==273 and hist['gap_1']==335 and hist['gap_2']==12
    assert a1_flow[0]==dict(no_eligible_positive=291,no_strict_gap=259,keep=218)
    assert [cap_hist[k] for k in range(7)]==[289,67,58,56,44,62,192]
    assert sum(len(m) for _,m in edges[0])==2232
    assert sum(w['missing_old'] for w in waves)==2 and not sum(w['missing_new'] for w in waves)
    assert [w['new'] for w in waves]==[881,636,447,243]
    assert [w['reuse'] for w in waves]==[793,597,461,209]
    assert [w['swapped'] for w in waves]==[4,5,0,3]
    common = [z[0] for z in read('shared71','slots-1.jsonl')]
    assert sorted(common)==sorted(orig.keys() & blind.keys())
    shared = tuple({i:d[i] for i in common} for d in (orig,blind))
    nat125 = subset(full,'poolcap',blind)
    nat158 = subset(integer,'a1nat',full)
    groups={'main':(orig,blind),'shared71':shared,'poolcap':(full,nat125),'a1nat':(integer,nat158)}
    arms={k:[blocks(d,k,t,raw) for t,d in enumerate(g,1)] for k,g in groups.items()}
    assert [a['pairs'] for v in arms.values() for a in v]==[218,125,71,71,158,125,347,158]
    assert [a['steps'] for v in arms.values() for a in v]==[28,16,9,9,20,16,44,20]
    old=triples(orig,blind)
    extra=triples(full)-old
    cur=triples(integer)
    refs=[len(cur&old),len(cur&extra),len(cur-old-extra)]
    assert refs==[187,4,156] and len(triples(nat158)-cur)==0
    assert (len(triples(full)&old),len(extra))==(107,51)
    assert len(triples(*shared)-old)==0
    yield_stats={}
    for k,groupset in groups.items():
        for arm,d in enumerate(groupset,1):
            lengths=[(raw[i][2][p][0],raw[i][2][n][0]) for i,(p,n) in d.items()]
            yield_stats[k+'-'+str(arm)]=dict(positive_chars=sum(x for x,y in lengths),
                    negative_chars=sum(y for x,y in lengths),positive_longer=sum(x>y for x,y in lengths),
                    positive_gt2500=sum(x>2500 for x,y in lengths),negative_gt2500=sum(y>2500 for x,y in lengths),
                    absolute_gap=sum(abs(x-y) for x,y in lengths))
    return dict(characters=yield_stats,integer_cap=a1_flow[0],integer_nat=a1_flow[1],hist_cap=cap_hist,
                refs_poolcap_old_new=[len(triples(full)&old),len(extra)],
                strata=strata,fully_scored_brackets=complete,integer_diagnostics=hist,slots=reasons,valid_integer_pairs=comparable,tied_maximum=ties,
                accepted_by_question=dict(sorted(size.items())),eligible_cap=capped,
                blind_capped=flow[0],blind_natural=flow[1],supply=expanded,waves=waves,
                shared=overlap(orig,blind),subset=overlap(nat158,full),
                cap_to_nat=overlap(blind,full),a1_to_nat=overlap(orig,integer),
                refs_main_pool_new=refs,arms=arms)
