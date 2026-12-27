"""Independent upper bound. No model, evaluation labels, guesses at golden answers or content output."""
from base import *
import re,collections
def main():
    b=get(OUT/'checks/closed.json');tests=get(OUT/'checks/closed-matches.json')
    realm=set(get(V/'checks/training-data.json')['label_BPE']);reg=re.compile('([0-9]+|(?<!\\w)(?:'+'|'.join(map(re.escape,sorted(realm)))+')(?!\\w))')
    def shape(s):
        q=reg.split(s)
        return digest([v if i%2==0 else ['D' if v.isdigit() else 'L'] for i,v in enumerate(q)])
    training={shape(r['question']) for r in get(V/'data/train-directions.json')}
    rows={r['key']:r for r in get(V/'data/blind-directions.json')}
    held=get(V2/'private/inventory.json');ex=set(get(V2/'exclusions.json')['sealed_machine_only'])
    cap=sum(shape(rows[k]['question']) in training for u in ex for k in held[u]['keys'])
    groups=collections.defaultdict(list)
    for u,v in held.items():
        if u.startswith('sealed/'):
            ins=[rows[k] for k in v['keys']]
            assert th(ins[0]['question'])==th(ins[1]['question'])==v['question']
            groups[tuple(sorted(th(r['target']) for r in ins))].append(u)
    assert len(groups)==192 and all(len(v)==2 for v in groups.values()) and len({k for u in groups for k in u})==384
    assert len(tests)==len(ex)==137 and {t['unit'] for t in tests}==ex
    blocked=set(b['remaining_quarantine']);shapes=collections.Counter(2-len(set(v)&blocked) for v in groups.values())
    assert (shapes[2],shapes[1],shapes[0])==(b['complete_sources'],b['partial_sources'],b['unavailable_sources'])
    assert cap==b['n_individually_isomorphic']==b['n_jointly_isomorphic']==0
    write('checks/independent-closed.json',dict(optimistic_question_only_matches=cap,sources_by_retained_variant_count=shapes,input_gold_or_winner_read=False,question_or_target_written=False,method='Normalize all registry words and all digit spans even in otherwise-fixed positions. Zero matching question shapes against ALL training directions rules out an exact admitted template. Re-group from unordered original target SHA-256 pairs, two variants per group, both candidate hashes exclusive to it.'))
if __name__=='__main__':main()
