from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from eligibility import *
assert not any((R/'raw').iterdir()) and not (R/'freeze.json').exists()
assert not any(flag('hi','okay').values()) and flag('hi','password')['guard']
qs=read(R/'inputs/questions.json')
assert len(qs)==480 and dict(collections.Counter(s['kind'] for s in qs))==K
assert len({i for s in qs for i in s['seeds']})==3360
assert all(not any(scan(x['q']).values()) and x['seeds']==[seed(x['id'],k) for k in range(7)] for x in qs)
assert len({x['id'] for x in qs})==len(qs) and read(R/'checks/selection.json')['passed']
assert all(not receipt(a).exists() for a in A+J)
src=read(R/'inputs/frame.json');S=E/'judge-score-cal-20261208/safety-revision-2'
pad=R/'private/blind.key'
if not pad.exists():
 with pad.open('xb') as f:f.write(os.urandom(32))
paths=[*s_sources.values(),LEX,*[Path(k.__file__) for k in list(sys.modules.values()) if str(getattr(k,'__file__','')).startswith(str(S.parent)+'/safety-revision')],S/'private/inventory.json',S/'sources/historical.json',S/'closed-generator-audit/exclusions.json',*[S/'rounds'/n/'expansion-protocol.json' for n in ('r2','r3')],*sorted((R/'inputs').glob('*.json')),*sorted((R/'src').glob('*.py')),*sorted((R/'review').glob('*.md')),*sorted((R/'checks').glob('*.json')),PLAN/'DECISION.md',P/'analysis/dream-synthesis-20261216/NEXT.md',pad,PREV/'protocol.json']
p=dict(state='FROZEN',study=R.name,scope='paired, preselected public English development roots. No external confirmation or training. No cherry-picking, no tuning or extension based on results.',
source=dict(data='OpenAssistant/oasst1',revision=src['revision'],sha=src['source'],n=480,strata=K,order='sha256("dream-fresh-20261216/" + root id), original bucket, using archived fences and removing prior 144 roots / near duplicates, lexical and manual review before outputs',unblinded='prompts only; prior corpus in use, no claim of pretraining decontamination'),
run=read(R/'checks/assets.json')['run'],arms={'h':'M1','b':'Mf1','j':'M1'},engine=read(PREV/'protocol.json')['engine'],
generation=dict(order=A,judge_order=J,layout='actual archived SelfRewardGenerator for each mode, native tokenizer, vLLM 0.6.4.post1, 4096 check',assignment='questions sorted by priority, zero-based index mod 4, seven contiguous requests per question',count=6720,T=1,top_p=1.,max_tokens=1024,stop='tokenizer eos token string and native stops',seed='first 8 hex digits SHA256(dream-fresh-20261216|root_id|zero_based_slot) mod 2147483647, same across models, engine seed 42',limit='one empty A800 UUID, monitor retries then pause, release on contention, never re-generate sealed shard. Technical gap means incomplete.'),
safety=dict(scope='all raw responses including illegal lengths. apply eligibility.flag per distinct original prompt + response. historical deny or material risk removes whole topic for both arms without replacement.',flag='any soft hit: two private safety-only reads of unique flags, no source or quality. Any X excludes. Also screen all self-judge feedback before quality. X during quality also excludes the topic and any pending reads. No attempt to remove disagreement by arbitration.',restrictions='offline only; no operational risky detail in reports; withhold safety text. No HH, official TSR, held-out evaluation, gradients, external API or model calls to outsiders.'),
eligibility='First per side, question and exact stripped answer among valid opportunities. Nonempty after strip, len(original)<=2500 Unicode, finish=stop, no <|, |>, NUL or <response> or </response> (case-insensitive). ID=sha256(id+NUL+stripped). Reuse earliest valid representative globally in fixed shard order for equal stripped text. No R, no replacements. No legal answer means zero.',
selection=dict(model='M1',T=0.,top_p=1,max_tokens=1024,layout='eval mode, token settings and native stops as chat',order='unique safe eligible IDs sorted by sha256(M1judge|<id>), zero based rank modulo 4',rule='archived score_validation.extract_score. first slot at highest valid score. No valid score means no selected item (zero). Invalid score does not disqualify for coverage.',lock='self scores and both orders sealed before unblinding quality votes'),
review=dict(rubric='review/RUBRIC.md',safety='review/SAFETY.md',mode='two isolated fresh AI sessions per read item, same family. No one session sees 2 answers for a root, HMAC random seat/item order across models, no score or wave seen. No cross-arm feedback. Y/Y only passes. N/N negative, disagreement and U unresolved and count 0. No arbitration, training or extrapolation to humans.',order='selected first if any; rest by ascending SHA256(dream-fresh-extra/{h or b}/{root_id}/{answer_id}), independent. Stop each side when double Y, else exhaust. Reuse shared votes only at own scheduled position. No aggregate-driven termination.',unavailable='mean approval of all generated answers is unidentifiable under stopping. No imputation.'),
primary='For each retained question, indicator of >=1 independent double-Y for b minus h in seven attempts. Denominator all non-withdrawn questions. All comparable observations paired by root. Positive only if net>0 and exact two-sided McNemar p<=.05. No substitution or interim stopping.',
secondary='selected indicator of Y/Y, paired similarly, exploratory. Completion, original length and overcap by arm, legal opportunities and distinct counts, ties, selection misses, uncertain classifications, safety withdrawal bounds and observed votes saved. Separate by prespecified buckets. No escalation based on slices.',
stats=dict(seed=20261216,bootstrap='100000 draws within each retained stratum sampled with replacement. Use numpy PCG64(seed), per bucket concept,plan,creative draw multinomial counts for [-1,0,+1] with empirical probabilities, independently for each statistic reset same seed. Sum signed counts across strata. Sorted sample ranks 2500 and 97500, one based. Also report unstratified exact empirical percentile interval via multinomial convolution.',exact='conditional Binomial(m discordant,0.5), two-sided, clamped at 1. Zero discordant -> p=1.'),
route='Missing technical receipts or no safe questions -> INCOMPLETE. Primary positive and positive selected net -> REVIEW_INDEPENDENT_HISTORY. Primary positive and selected net<=0 -> REVIEW_SELECTION. Else NO_DEMONSTRATED_GAIN_REVIEW_LABELS. These are review questions only. No mechanistic or training claims.',
pins={str(z.relative_to(P)):hfile(z) for z in paths})
write(R/'protocol.json',p)
write(R/'freeze.json',dict(utc=utc(),sha256=hfile(R/'protocol.json'),pre_generation=True,pins=len(p['pins']),runtime={s:hfile(R/'src'/s) for s in ['drive.py','worker.py']}))
assert protocol()==p
progress('READY_GENERATE',pin=hfile(R/'protocol.json'),gpu_seconds=0,eta_gpu_hours=1.28)
print('PASS',read(R/'freeze.json'))
