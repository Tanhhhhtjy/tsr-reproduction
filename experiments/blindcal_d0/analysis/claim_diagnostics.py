"""Post-hoc transport-independent necessary bounds. This cannot relabel or certify a prefix."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
def read_claim(text,q,r,swap):
    # Independent of the precise second sentence or scoring frame. English case and punctuation ignored.
    from truth import claim
    expected=[claim(q,x)[1].casefold()for x in r['candidates'][::1-2*swap]]
    first=text.splitlines()[0]
    mentions=re.findall(r'\b([AB])\s+claims\s+([A-Za-z0-9]+)',first)
    got=[x[1].casefold()for x in mentions]
    status='unresolved'
    if [x[0]for x in mentions]==['A','B']:
        if got==expected:status='aligned'
        elif got==expected[::-1]:status='reversed'
        elif got[0]==got[1]and got[0]in expected:status='duplicates_one'
        else:status='other_value'
    want=['correct'if x==r['gold'].casefold()else'incorrect'for x in expected]
    second=text.splitlines()[1].strip() if len(text.splitlines())>=2 else ''
    dec=re.findall(r'\b([AB]) is (incorrect|correct)(?!\s+or\b)',second)
    observed=[z[1]for z in dec]
    decision=('unresolved'if [z[0]for z in dec]!=['A','B']else 'correct'if observed==want else 'conflict')
    return dict(status=status,verdict=decision,first=first,second=second,claims_ordered=expected,verdict_ordered=want)
def main():
    clear_devices();verify_pin()
    p=read(PRIV/'program.json');a=read(D/'tables/primary-scores.json');w=read(D/'tables/primary-view.json')
    d=read(D/'seals/native-blocks.json')
    idx=read(D/'seals/pair-index.json')
    groups=defaultdict(Counter);ledger={};roots=defaultdict(lambda:defaultdict(list))
    for k,r in p.items():
        g=w[k];t=d[k]
        source=r['source']
        for arm in ['native','control']:
            rows=[job_id(k,arm,j)for j in range(2)]
            pair=[a[uid]for uid in rows]
            record=[read_claim(it['output'],r['question'],r,i)for i,it in enumerate(pair)]
            cc=[z['status']for z in record];dd=[z['verdict']for z in record]
            hard=g[arm]['miss_or_flip'];miss=not g[arm]['correct'];flip=g[arm]['flip']
            fail=any(z in ('reversed','duplicates_one','other_value') for z in cc)
            ok=cc==['aligned']*2
            claim_possible=not fail
            decision_possible='conflict' not in dd
            possible=claim_possible and decision_possible
            invalid=g[arm]['order']=='invalid'
            layout_same=all(idx[job_id(k,'native',s)]['row']['layout']==idx[job_id(k,'control',s)]['row']['layout']for s in range(2))
            ledger[k+'/'+arm]=dict(k=k,arm=arm,hard=hard,claims=record,
               claim_contradiction=fail,necessary_upper=claim_possible,claim_and_verdict_upper=possible)
            keys=['overall',r['family'],r['style'],'legacy' if r['family']in OLD else 'proxy']
            if hard:keys.append('hard')
            if miss:keys.append('miss')
            if flip:keys.append('flip')
            if g[arm]['correct']:keys.append('correct')
            for key in keys:
                name=arm+'/'+key
                z=groups[name];z['views']+=1
                z['hard']+=hard;z['miss']+=miss;z['flip']+=flip;z['miss_flip']+=miss and flip
                z['both_aligned']+=ok;z['aligned_and_both_verdicts']+=ok and dd==['correct']*2
                z['aligned_and_verdict_conflict']+=ok and not decision_possible
                z['aligned_no_verdict_conflict']+=ok and decision_possible
                z['any_claim_contradiction']+=fail
                z['claim_upper']+=claim_possible;z['claim_and_verdict_upper']+=possible
                z['fully_certified']+=g[arm]['faithful'];z['invalid']+=invalid
                z['both_inputs_identical']+=layout_same
                z['hard_same_layout']+=hard and layout_same
                z['any_cap']+=any(idx[uid]['row']['stop']=='CAP'for uid in rows)
                z['longer_than_two_lines']+=all(len([line for line in x['output'].split('Score A:')[0].splitlines()if line.strip()])>2 for x in pair)
                z.update(cc)
                if hard:
                    z['hard_claim_upper']+=claim_possible
                    z['hard_missing_scores']+=invalid
                roots[name][source].append(dict(invalid=invalid,success=not miss,hard=hard,correct_or_missing=not miss or invalid,matched=layout_same,claim_ok=ok))
    for name,rows in roots.items():
        z=groups[name]
        for sid,twins in rows.items():
            if len(twins)!=2:continue
            z['sources']+=1;z['unreadable_source']+=any(t['invalid']for t in twins)
            z['double_ok']+=all(t['success']for t in twins)
            z['even_if_every_missing_fixed']+=all(t['correct_or_missing']for t in twins)
            z['no_changed_prior']+=all(t['matched']for t in twins)
            z['cannot_move_by_prior']+=all(t['matched']for t in twins)and not all(t['success']for t in twins)
            z['either_order_claim_correct_twins']+=all(t['claim_ok']for t in twins)
    write(D/'tables/claim-diagnostics.json',dict(scope='Post-hoc necessary bounds only, no new certification. Unparsed statements counted as potentially good. Explicit claims are read from the first line against the independently resolved candidate; verdicts use only directly stated second-line attributions.',strata=groups,protocol=pin()))
    put(D/'tables/claim-lines.jsonl',''.join(compact(v)+'\n' for v in ledger.values()),True)
    for name in ['native/hard','control/overall','control/dual_front','control/proxy']:print(name,compact(groups[name]))
if __name__=='__main__':main()
