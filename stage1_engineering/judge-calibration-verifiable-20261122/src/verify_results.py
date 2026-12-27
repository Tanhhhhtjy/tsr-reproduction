"""Recount every raw trajectory/direct pair, including maximum attainable sample size."""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
from validate import assess,choices

def main():
    res=read(W/'results.json');proof=read(W/'provenance.json');plan=read(W/'plan.json')
    pairs=read(W/'pairs.json');labs=read(W/'labels.json')
    assert len(proof['generation_sha256'])==384 and res['USD']==0 and res['trained'] is False
    for name,h in proof['generation_sha256'].items():assert filehash(W/'generations'/name)==h
    for name,h in proof['outputs'].items():assert filehash(W/name)==h
    for path,h in proof['source_inputs'].items():assert filehash(path)==h
    seen=set()
    for fam,stats in res['families'].items():
        rows={r['id']:r for r in plan['rows'] if r['family']==fam}
        selected={p['id']:p for p in pairs['selected'][fam]}
        assert len(selected)==stats['retained']
        valid_rows=0;possible_long=0;actual_long=0;close=0;positive=negative=unknown=0;tokens=0
        for rid,r in rows.items():
            rr=[read(W/'generations'/f'{rid}-{k}.json') for k in range(8)]
            assert len({v['seed'] for v in rr})==8
            ass,cs=choices(r,rr)
            stored=labs[rid]
            for a,b,raw in zip(ass,stored,rr,strict=True):
                assert all(a[k]==b[k] for k in a)
                v,reason,_=assess(r,raw);assert (v,reason)==(a['label'],a['reason'])
                positive+=v=='+';negative+=v=='-';unknown+=v=='unknown';tokens+=len(raw['token_ids'])
            valid=[p for p in cs if all('duplicate_protected' not in stored[p[s]] for s in ('pos','neg'))]
            assert valid==pairs['all_eligible'][rid]
            valid_rows+=bool(valid);possible_long+=any(p['nonshort'] for p in valid)
            if rid in selected:
                x=selected[rid];assert x in valid
                a,b=rr[x['pos']],rr[x['neg']]
                assert assess(r,a)[0]=='+' and assess(r,b)[0]=='-'
                assert r['judged_prompt']==r.get('aug',r['orig'])
                if fam in ('B','V'):assert a['mode']=='augmented' and b['mode']=='original'
                assert rid not in seen;seen.add(rid)
                actual_long+=len(b['text'])>=len(a['text'])
                close+=5*abs(len(a['text'])-len(b['text']))<=min(len(a['text']),len(b['text']))
        # Existence bound for one pair per prompt at 55%; independent of DP ranking implementation.
        max_k=min(valid_rows,100*possible_long//55)
        assert stats['retained']==max_k
        assert actual_long==stats['nonshort'] and 100*actual_long>=55*max_k
        assert close==stats['retained_within_20pct'] and (positive,negative,unknown,tokens)==tuple(stats[k] for k in ['positive','negative','unusable','output_tokens'])
    save('verification.json',dict(passed=True,raw_files=384,retained=len(seen),inputs_and_outputs_verified=True,all_pairs_recounted=True,maximum_balanced_coverage_closed_form=True,external_judge_used=False,results_sha256=filehash(W/'results.json'),source=filehash(Path(__file__))))
    print('PASS 384 replayed; final direct pairs:',len(seen))
if __name__=='__main__':main()
