from pathlib import Path
import json,sys,collections,math
sys.path.insert(0,str(Path(__file__).parent))
from common import *
a=json.loads((E/'audit.json').read_text());idx=json.loads((E/'index.json').read_text());r=read_rows()
# Record references instead of duplicating the copyrighted answers. The pair
# orientation is explicit; the immutable source contains the verbatim strings.
with (E/'directed-pairs.jsonl').open('w') as fd:
 for ix in idx:
  if ix['role']!='judge':continue
  row=r[ix['row']];c='response_'+str(ix['winner']);b='response_'+str(3-ix['winner'])
  assert (row['preference_strength']<0)==(c=='response_1')
  fd.write(json.dumps(dict(split=ix['split'],row=ix['row'],group=ix['group'],prompt_sha256=ix['prompt_sha256'],chosen=c,rejected=b,chosen_sha256=key(row[c]),rejected_sha256=key(row[b])))+'\n')
judges=sorted([x['row'] for x in idx if x['split']=='train' and x['role']=='judge'],key=lambda i:key(f'train:{SEED}:{i}'))
pool=sorted([x['row'] for x in idx if x['split']=='train' and x['role']=='replay_pool'],key=lambda i:key(f'{SEED}:{i}'))
val=[x['row'] for x in idx if x['split']=='val' and x['role']=='judge']
dump(E/'schedule.json',dict(train_pair_order=judges,replay_pool_order=pool,validation_direct=val,mix='4 pairs successive, both orders, then one replay; weight per judgment view 0.8/(actual number of views in block), 0.2/replay. Seeded equal A/B presentation for every pair. Stop cache generation when enough natural answers are obtained or pool exhausted; cycle usable cache in a documented deterministic order if needed.'))
reg={x['name']:x for x in a['corpora']}
def sample(tag,n):
 return sorted(range(reg[tag]['count']),key=lambda i:key(f'gen-guard:{SEED}:{tag}:{i}'))[:n]
protocol=T/'analysis/judge-seqpair-20261121/protocol.json';vf=T/'engineering/judge-seqpair-20261121/sample-verification.json'
p=dict(stage='proposed evaluation workflow; no quality evaluations run in this preflight',baseline='B0: exact M1 without adapter, identical native generation/judge wrappers, sample order, decoding and scoring to B1.',comparison='B1: same M1 plus the one shared adapter, single fixed epoch, no external model-generated preference labels. No historic signal or alternate adapter. Any later M-B1 requires a distinct authorization and untouched confirmation set.',public_validation=dict(source='schedule.json / validation_direct',once='Score both orders for B0 and frozen B1. Report prompt-level accuracy, balanced accuracy by canonical winning slot, both-order agreement, exact ties, total A/B probability mass and both logit margins, gap by preferred length/strength and multi-turn flag. Group bootstrap B1-B0 accuracy and swap consistency.',proposed_gate='Positive paired accuracy difference with 95% lower bound >0 and B1 both-order agreement >=0.80. Report ties as errors. Use only public validation for public-stage decisions; no selection on TSR/4o.'),
 generation_retention=dict(indices={k:sample(k,200) for k in ['IFEval','GSM8K']},source_pins={k:reg[k] for k in ('IFEval','GSM8K')},decode='Same B0/B1 ordinary chat, greedy T=0, max_new_tokens=1024, tokenizer eos. No minimum length. Use strict prompt-level IFEval and GSM8K deterministic final-number exact match with frozen parser; never execute candidate content. Freeze evaluation software revision before running. Record length, EOS/cap rate, refusal/empty rate; both answers and per-question difference.',proposed_noninferiority='Each benchmark paired B1 minus B0 95% bootstrap lower bound >= -0.05 (absolute fraction). If too wide, inconclusive and no progression. Review paired length and cap changes; meaningful generation loss blocks advancement.'),
 tsr=dict(protocol=str(protocol),protocol_sha256=sha(protocol),sample_evidence_sha256=sha(vf),stage='only after freezing adapter and passing public validation and both retention guards; reuse existing direct 4o labels strictly once for final measurement of this B1, no prompt/weight/replay/threshold tuning',fixed='24 equal-length clear: balanced accuracy >=0.65 AND question bootstrap 95% lower bound >0.50; 8 short winners: >=4/8 and exact binomial interval. Report B0 paired results, order stability, lengths. Existing revealed development data only; passing these gates is not confirmation of generic quality.',official_generation_comparison='If requested separately use official cap2500/eval T=0, LC Win, Raw Win and length. No API in this phase.'),
 stop=['Bad data pin, split overlap among retained rows, label sign/swap mismatch or reserved-token masking error','Idle UUID unavailable, nonfinite loss/gradient, unintended base parameter update, OOM or truncated judgment','No usable replay cache, or retention/public judging gate fails; unresolved interval stays unresolved','Any TSR miss ends evaluation of this frozen B1; changes require a new plan and fresh independent confirmation.'])
dump(E/'evaluation-plan.json',p)
