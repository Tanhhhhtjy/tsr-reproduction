"""Metadata-only deterministic selection. No token tapes, masks based on predicted winner, scores or results enter the ranking."""
from common import *
from collections import Counter,defaultdict
from fractions import Fraction
PREFIX='PairCal/drift-gate-2/20261213/'
STYLES=('dual_back','dual_front','natural_cot','short')
def rank(kind,k):return h((PREFIX+kind+'/'+k).encode())
def keyset(entries):return {x.rsplit('/',1)[0] for x in entries}
def meta():
    layouts=frozen(P/'inputs/train-layouts.json'); loop=frozen(P/'inputs/closed-loop.json')
    src=frozen(SAFE);prog={r['id']:r for r in frozen(PROG)}
    human={f"{e['position']:04d}":e for b in src for e in b['human'] if e['safety_allowed']}
    must(len(layouts)==5925 and len(prog)==1152 and len(human)==4773 and set(layouts)==set(prog)|set(human))
    must({x['view'] for b in src for x in b['program'] if x['safety_allowed']}==set(prog))
    plan=rd(EL/'plan.json')
    must(plan['protocol']==PIN and len(plan['schedule'])==len(src)==1277)
    must(plan['drift']==frozen(P/'inputs/anchors-witness.json')['drift'])
    def training(b):return {t['key'] for t in b['terms']}
    def raw_sources(b):
        return {f"{x['position']:04d}" for x in b['human'] if x['safety_allowed']}|{x['view'] for x in b['program'] if x['safety_allowed']}
    # Exclude even originally scheduled masked peers. A cache entry alone is not exposure.
    rm={'packed_BT_1_64':set().union(*(training(b) for b in plan['schedule'][:64])),
        'raw_slots_1_64':set().union(*(raw_sources(b) for b in src[:64])),
        'loop128':set(sum(loop['steps'],[])),'loop32':set(loop['probe']),
        'previous_drift':set(sum(plan['drift'].values(),[])),
        'comparison_KL':keyset(sum(plan['anchors'].values(),[]))}
    must(len(rm['comparison_KL'])==72 and len(rm['loop128'])==128 and len(rm['previous_drift'])==len(rm['loop32'])==32)
    must(all(x<=layouts.keys() for x in rm.values()))
    must(all(len(plan['anchors'][k])==n2 for k,n2 in [('open_kl',96),('program_kl',48)]))
    return layouts,human,prog,rm
def frame():
    layouts,human,prog,rm=meta()
    block=set.union(*rm.values())
    disallowed_sources={prog[k]['source'] for k in block if k in prog}
    disallowed_rows={human[k]['row'] for k in block if k in human}
    def excluded(k):
        return (prog[k]['source'] in disallowed_sources) if k in prog else (human[k]['row'] in disallowed_rows)
    sibling={k for k in layouts if excluded(k)}
    qseen={layouts[k]['question'] for k in sibling}
    used_pairs={tuple(sorted(layouts[k]['targets'])) for k in sibling}
    eligible=[k for k in layouts if k not in sibling and layouts[k]['question'] not in qseen and tuple(sorted(layouts[k]['targets'])) not in used_pairs]
    return layouts,human,prog,rm,eligible
def select():
    layouts,human,prog,rm,eligible=frame()
    selected=[]; labels={};picked=set(); qs=set(); pairs=set()
    kindof=lambda k:'program' if k in prog else 'human'
    stratum=lambda k:prog[k]['style'] if k in prog else 'human'
    for style in (*STYLES,'human'):
        quota=32 if style=='human' else 8
        remaining=quota
        for k in sorted((k for k in eligible if stratum(k)==style),key=lambda k:(rank(kindof(k),k),k)):
            kind=kindof(k); data=layouts[k]
            subject=prog[k]['source'] if kind=='program' else human[k]['row']
            q=data['question'];targets=tuple(sorted(data['targets']))
            if subject in picked or q in qs or targets in pairs:continue
            picked.add(subject);qs.add(q);pairs.add(targets)
            selected.append(dict(key=k,kind=kind,style=style,source_id=subject,question_sha=q,rank_sha=rank(kind,k),
                target_sha=data['targets'],physical=data['physical'],layout=dict(zip(['AB','BA'],data['layout']))))
            labels[k]=(human if kind=='human' else prog)[k]['winner_slot']
            remaining-=1
            if not remaining:break
        must(not remaining,'unfilled stratum; no replacements')
    must(len(selected)==len(labels)==64)
    proof=dict(rank_prefix=PREFIX,frame=Counter(stratum(k) for k in eligible),exclusions={k:dict(n=len(s),by_domain=Counter(kindof(x) for x in s)) for k,s in rm.items()},
        union_exact=len(set.union(*rm.values())),expanded_excluded=5925-len(eligible),selected=Counter(r['style'] for r in selected),pool_before_exclusions=5925,
        rank_inputs='domain/key only, preselect exclusions without scores or text; active/inactive BT status of candidate is not an inclusion requirement',
        frame_hash=h(line(sorted(eligible)).encode()),excluded_hash=h(line({k:sorted(v) for k,v in rm.items()}).encode()))
    return selected,labels,proof
def main():
    selected,labels,proof=select()
    seal('inputs/sample.json',selected);seal('private/targets.json',labels)
    # Join gold after selection. No solver/language text is passed to a generation process.
    ps={r['id']:r for r in frozen(PROG)}
    source=frozen(E/'judge-verify-cal-20261207/data/train-sources.json')
    lookup={s['source']:{v['variant']:v['value'] for v in s['rows']} for s in source}
    truth={}
    for t in selected:
        if t['kind']=='program':
            k=t['key']; z=ps[k]; menu=lookup[z['source']]
            truth[k]=dict(gold=menu[z['variant']],foil=menu[1-z['variant']])
    must(len(truth)==32)
    seal('private/values.json',truth)
    seal('checks/selection.json',proof)
    print('selected 64 pairs, 128 directions. frame by stratum:',dict(proof['frame']),digest(OUT/'inputs/sample.json'))
if __name__=='__main__':main()

