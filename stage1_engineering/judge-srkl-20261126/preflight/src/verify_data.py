"""Independently rejoin original human tables, parse target bytes and replay L's 1,277 step receipts."""
import collections,gzip,json,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import *
from transformers import AutoTokenizer
def main():
    isolate();raw=lambda p:[json.loads(s) for s in gzip.open(p,'rt')]
    manifest=load(OUT/'inputs/sources.json');pairs=load(OUT/'inputs/pairs.json');replay=load(OUT/'inputs/replay.json')
    tok=AutoTokenizer.from_pretrained(manifest['base']['path'],local_files_only=True)
    ratings=raw(DATA/'train.jsonl.gz');pref=raw(DATA/'preference.jsonl.gz')
    dims=['verbosity','correctness','helpfulness','coherence','complexity']
    source_refs=collections.Counter((v['prompt'],v['response']) for v in ratings)
    ldir=W/'formal/runs/L';proof=load(ldir/'fit-verification.json');assert proof['verified']
    pattern=re.compile(r'Verbosity: ([AB=])\nCorrectness: ([AB=])\nHelpfulness: ([AB=])\nCoherence: ([AB=])\nAnswer: ([AB])')
    weak=short=more_verbose_loser=more_helpful_winner=0;targets=set();literal_len=collections.Counter()
    margins=collections.Counter()
    for block in range(1277):
        fname=f'{block+1:04}.json';p=ldir/'steps'/fname;pin(p,proof['step_hashes'][fname]);orig=load(p)
        assert orig['step']==block+1 and len(orig['pairs'])==4 and orig['replay']['position']==replay['block_positions'][block]
        for offset,lrow in enumerate(orig['pairs']):
            r=pairs[4*block+offset];rr=pref[r['row']];assert r['row']==lrow['row'] and r['band']==lrow['band'] and r['L_weight']==lrow['w']
            vals=[ratings[i] for i in r['score_rows']];z=rr['preference_strength']
            votes=sorted(v['strength'] for v in rr['all_preferences_unprocessed'] if v['strength']!=-100);k=min(3,len(votes))
            windows=[votes[j:j+k] for j in range(len(votes)-k+1)];d=min(w[-1]-w[0] for w in windows)
            assert z and z in {round(sum(w)/k) for w in windows if w[-1]-w[0]==d}
            for j,x in enumerate(vals):
                assert x['prompt']==rr['prompt'] and x['response']==rr['response_'+str(j+1)] and source_refs[x['prompt'],x['response']]==1
                assert all(type(x[k]) is int and 0<=x[k]<=4 and x[k]==r['scores'][j][k] for k in dims)
            human=0 if z<0 else 1;weak+=abs(z)==1
            if len(vals[human]['response'])<len(vals[1-human]['response']):
                short+=1
                more_verbose_loser+=vals[1-human]['verbosity']>vals[human]['verbosity']
                more_helpful_winner+=any(vals[human][fld]>vals[1-human][fld] for fld in ('correctness','helpfulness'))
            for f,v in enumerate(r['views']):
                assert v['flip']==bool(f)
                left,right=vals[::(-1 if f else 1)]
                expected=['=AB'[(left[k]>right[k])+2*(left[k]<right[k])] for k in dims[:4]]
                expected.append('AB'[human^f])
                assert v['target_ids'][-1]==tok.eos_token_id
                actual=tok.decode(v['target_ids'][:-1],clean_up_tokenization_spaces=False)
                assert actual==v['target'] and list(pattern.fullmatch(actual).groups())==expected
                assert tok.decode([v['answer_id']])==' '+expected[-1] and v['answer_id']==v['target_ids'][-2]
                targets.add(actual);literal_len[len(v['target_ids'])]+=1
            assert [x.translate(str.maketrans('AB=','BA=')) for x in pattern.fullmatch(r['views'][0]['target']).groups()]==list(pattern.fullmatch(r['views'][1]['target']).groups())
            margins['same_four_scores_different_direct_winner_possible']+=all(vals[0][k]==vals[1][k] for k in dims[:4])
    assert len({r['row'] for r in pairs})==5108 and len(set(replay['block_positions']))==1191
    dump(OUT/'checks/data-independent.json',dict(verified=True,pairs=len(pairs),directions=10216,
         exact_side_keys=10216,direct_vote_checks=5108,historical_L_blocks=1277,mirrors=5108,source_dims=5,
         short_winners=short,short_winner_less_verbose_than_loser=more_verbose_loser,
         short_winner_higher_correctness_or_helpfulness=more_helpful_winner,weak_direct_preferences=weak,
         all_four_attribute_ties=margins['same_four_scores_different_direct_winner_possible'],target_lengths=dict(literal_len),
         grammar_patterns=len(targets),pairs_sha256=sha(OUT/'inputs/pairs.json'),replay_sha256=sha(OUT/'inputs/replay.json'),code=sha(Path(__file__))))
if __name__=='__main__':main()
