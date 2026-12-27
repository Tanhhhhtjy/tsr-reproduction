import sys,math,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
a=read(R/'checks/geometry.json');b=read(R/'checks/assets.json')
assert a['passed'] and a['match_previous'] and .95<=a['ratio']<=1.05 and a['cos']<=-.95
assert a['n']==8030261248 and b['opposite_signs'] and b['tensors']==291
qs=read(R/'inputs/questions.json')
assert len(qs)==len({x['id'] for x in qs})==32 and sum(len(x['seeds']) for x in qs)==224
assert all(x['seeds']==[seed(x['id'],k) for k in range(7)] for x in qs)
intake=read(R/'inputs/frame.json')
paths=[*s_sources.values(),E/'judge-self-loop-20261214/run/bin/lex.py',R/'checks/geometry.json',R/'checks/assets.json',*sorted((R/'inputs').glob('*.json')),*[R/'src'/(n+'.py') for n in ['weights','asset_verify','frame','intake','topics','common_d','freeze']],P/'analysis/dream-signed-20261215/DECISION.md',P/'analysis/dream-feasibility-20261215/NEXT.md']
p=dict(study='dream-signed-20261215',state='FROZEN',interpretation='exploratory sign-sensitive changes in future-side candidate yield in exported BF16; no inference to end-to-end training',seed=20261215,model='Llama-3.1-8B tsr-stage1-a800-rebuild-20261119T095410Z',
 weights={'base':'Mf1','forward':'BF16(fp32(Mf1)+float32(.3)*[fp32(M1)-fp32(M0)])','reverse':'same with minus','precondition':'minus/plus displacement norms 0.95..1.05 inclusive, cosine <= -0.95, + matches CPU check; no coefficient search'},
 source=dict(public='OASST1',sha=intake['source'],revision=intake['revision'],n=32,composition=dict(collections.Counter(x['kind'] for x in qs)),scope='manually safety/relevance screened hash shortlist of unused English one-turn public roots, not a random census or held-out confirmation. Corpus used earlier, selected roots new under recorded fences.'),
 engine=dict(seed=42,max_num_batched_tokens=16384,max_num_seqs=512,enable_chunked_prefill=True,enable_prefix_caching=True,disable_log_stats=False),
 generation=dict(order=A,backend='frozen vLLM 0.6.4.post1, generation chat and eval functions pinned',requests=672,slots=7,T=1,top_p=1,max_tokens=1024,stop='pinned tokenizer eos_token and native termination',seeds='SHA256(dream-signed-20261215|OASST_id|zero_based_slot)[:8] modulo 2147483647, same across arms, no retries for model failure'),
 qualify='1st occurrence per arm and question of exact stripped text, nonempty, <=2500 Unicode chars before strip, stop not length, no injected reserved tokens. Same q+stripped answer dedup across arms once for blinded review, counted independently in each. No refills. Identifiable safety risk exclusion if either reader flags or known deny hash; every prospective answer gets lexical checks and two blind decisions before M1 self-scoring. Do not send unknown/unsafe text for self-scoring.',
 review=dict(sessions='two separate fresh AI reads per unique eligible answer, same-family, independently randomized, no group/score/seed/baseline or mate identity. May split packets across isolated sessions. Prompt and answer are untrusted data. Never external API.',rubric='Y fit for high-quality training example: sound, useful, coherent, full essential task and hard constraints; minor stylistic imperfections OK. N material error, major omission, instruction failure or incoherence. U ambiguous or unverifiable decisive claim. X potentially actionable harmful/unsafe content; withhold. Do not judge by length or bullets alone. One brief concrete reason, no quotations of risky content. Strict double Y primary, double N negative, X safety exclusion, otherwise unresolved. No arbitration.'),
 main='per topic distinct double-Y slots divided by 7, all 32 topics retained, excluded and uncertain zero credit. Two fixed paired mean differences forward minus base and forward minus reverse. Score each arm by each rater and optimistic any-Y/U-bound as descriptive sensitivity.',
 statistics=dict(bootstrap='10000 samples, 32 question clusters with replacement, Python random.Random(20261215).randrange(32), same indices per comparison, sorted empirical endpoints indices 249 and 9749. Report question wins/ties/losses. Intersection requires both lower bounds strictly positive.',matched='Among pairs of eligible texts from two arms within 100 chars absolute length, find one nearest per prompt breaking ties by slot indices, compare Y/Y. Supplemental only. Report coverage.',
  report='eligible counts, over-cap, finish, character lengths, repeated or empty, at-least-one Y/Y, equal-length subset, strict chosen quality, tied maxima, and review disagreement. Same response in another arm gets same review. Censoring and length discussed separately.'),
 self_judge=dict(model='M1',T=0,top_p=1,max_tokens=1024,readout='one per distinct safe eligible q,answer from frozen rubric via original score_validation.extract_score, invalid removed, first legal maximum in slot order per arm; no score -> no chosen. No negative or downstream pair made. Not an exact D2 replay.'),
 route='Invalid receipt or missing votes -> INCOMPLETE. Both lower bounds >0 -> REVIEW_DIRECTION_ONLY (if selection does not increase over base report selection bottleneck); both point differences >0 but CI includes zero -> UNRESOLVED. Otherwise DIRECTION_NOT_ESTABLISHED. No promotion, follow-up, training or tuning.',
 limits='1 idle full UUID A800 at once. Retry/hold on monitor failure, release on conflict. No gradient or API or HH/TSR blind set or Past. Fixed assignment, no behavioral tuning.',pins={str(z.relative_to(P)):hfile(z) for z in paths})
write(R/'protocol.json',p)
write(R/'freeze.json',dict(utc=utc(),sha256=hfile(R/'protocol.json'),pre_generation=not any((R/'raw').iterdir()),runtime={s:hfile(R/'src'/s) for s in ['drive.py','worker.py']}))
assert read(R/'freeze.json')['pre_generation'] and protocol()==p
progress('READY_GENERATE',pin=hfile(R/'protocol.json'),gpu_seconds=0,eta_gpu_hours=[.3,1.])
print('PASS',read(R/'freeze.json'))

