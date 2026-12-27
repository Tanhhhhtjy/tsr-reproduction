"""Assemble final scientific specification without reading new model responses."""
from pairprobe import *
from build_inputs import save,SEAL
def main():
    old=json.loads((OUT/'archive/draft1/protocol-draft.json').read_bytes())
    f=ROOT/'analysis/judge-pairwise-probe-20261209/FREEZE_DECISION.md'
    text=f.read_text(); assert PROMPT==re.search(r'```text\n(.*?)\n```',text,re.S)[1]
    proof=json.loads((OUT/'checks/layout.json').read_bytes())
    p={k:old[k] for k in ('study','model','scope','sources','physical','inputs','paired','readout','generation')}
    p.update(status='FROZEN',launch_authorized=True,decision_sha256=filehash(f),normative_decision=text,
             prompt=dict(system=SYSTEM,rubric=RUBRIC,instruction=PROMPT,instruction_sha256=digest(PROMPT.encode()),instruction_tokens=len(encode(PROMPT))))
    p['physical']['evidence']=proof['panels'];p['generation']['cap']=CAP
    p['micro']=dict(pairs=24,orders=2,required_valid=44,total=48,selection='checks/micro-selection.json',stop='STOP_MICRO_FORMAT')
    p['reviewers']=dict(pairs=75,agents=2,choices=['A','B','TIE'],strict_requires_one_sentence=True,
         origin='prefer distinct agent families; no scores, source IDs, group ranks or program truth; grade using supplied packet only',same_min=45,same_fraction_min=.8,tie_votes_min_for_indist=76,same_max_for_indist=29,strict_fraction_below_for_indist=.65,
         report=['strict same/opposite, one/both tie, pooled ties/150, three-way agreements','per reviewer and consensus alignment with Delta','longer winner/strict consensus plus near/far by 20%','if >=15 consensus pairs with abs(Delta)>=.30: strict agreement with reference; if <60% flag 分数差距与独立判断无关'])
    p['interpretation']=dict(resolution=dict(wide_edges_min=63,abs_edge_min=.30,opposite_fraction_max=.20,range_groups_min=9,range_min=.30,constrained_groups_min=6,
       relative='sum six oriented gaps /7',constrained='highest <=2500 Unicode chars vs global minimum, original slots break exact ties, distinct stripped texts; relative and direct signed margins both >=.30',
       old_legal_global_top='report only'),retention=dict(hard='each public,pool,closed valid-pair >=95%; min Z>=.5 and mean Z>=.9 across all valid dual-mark orders (incl anchors); all 8 anchor directions correct; public and closed same-order consensus >=65% of both-order strict valid pairs; report all-pair rates as well',
       strata='short >=54/107 and long >=130/165',strong='hard + strata + public>=195 and closed>=104',statistical='hard + strata + public>=188 and closed>=98 + paired exact loss p>.10; strong takes precedence',p_loss='Pr[Binomial(gained+lost,.5)>=lost], on 192 matched binary source outcomes, p=1 if no discordance'),
       logic=['any retention loss -> STOP_FORMAT_LOSS','distinguishable + resolved -> REVIEW_PAIRWISE_TRAINING_DESIGN_ONLY','distinguishable + not resolved -> REVIEW_HARD_PAIR_SUPERVISION_ONLY','indistinguishable -> REVIEW_CANDIDATE_DIFFERENCES','partial -> REPORT_PARTIAL_ONLY'],
       missing='technical missing/corrupt -> INCOMPLETE. Natural missing score disqualifies order/pair, counted unsuccessful for fixed-denominator gates; any missing edge invalidates full group range.')
    p['reports']=['public total + short/near/long; paired controls raw_verify T3, raw_D T1, Cal_D T1, ScoreCal T3','closed 384 and 192 both; compare raw_verify104 and ScoreCal109','T3 primary, T1 descriptive; all slot scores, Z, signed and absolute Delta, |f+r|, direction class, exact ties, missing, EOS/cap, len and mark offsets','pool abs gaps >=.10/.30, 105 relative scores, 15 group ranges, old legal and new constrained pair, both signed margins, lengths','comparison before first marker: proportion of completed orders identifying a substantive weakness (specific attributed error/omission/limitation; generic ranking/praise alone excluded). Preserve per-order evidence and coding method.','three axes separately + joint interpretation; no autonomous training']
    p['cost']=dict(estimate_card_hours=[2.6,5.2],hard_limit=None,reference_effective_tok_per_s=9.9254,expected_seconds_formula='1998*mean_new_tokens/9.9254',max_tokens=1998*224)
    save('checks/cost.json',p['cost'])
    files=['micro-layouts.jsonl','checks/micro-selection.json','src/micro.py',*old['files']]
    p['files']={k:filehash(OUT/k) for k in files}
    save('protocol-draft.json',p)
if __name__=='__main__':main()
