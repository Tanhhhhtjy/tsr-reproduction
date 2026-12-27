from pathlib import Path
import sys,os,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import *
tests()
assert not (R/'freeze.json').exists()
frame=read(R/'private/initial.json');audit=read(R/'checks/intake.json')
write(R/'inputs/mechanical.json',example())
tally=collections.Counter(audit[i]['panel'] for i in frame)
assert tally==dict(extension=148,old=57) and sum(len(r)-1 for r in frame.values())==813
assert len({z['q'] for z in frame.values()})==205
for i,v in frame.items():
 assert all(digest(t)==audit[i]['hashes'][k] for k,t in v.items() if k!='q')
 assert digest(v['q'])==audit[i]['q']
 assert all(not blocked(t) for t in v.values())
 assert not any(w['historical'] or w['denied'] for w in read(R/'checks/screen.json')[i].values())
write(R/'checks/binding.json',dict(passed=True,panels=tally,sources=205,answers=813,checked='presence, sha256, distinct, vetoes, markup. Layout hash checked a second time at rendering.'))
p=read(D/'protocol.json')
names=['cedar','ash','pine','alder','maple','larch','aspen','yew','oak','elm','birch','beech','fir','spruce','hazel','lime','sage','clove','dill','rose','sun','moon','lake','wind']
def panels(code,n):
 return [[code+x for x in names[i*n:(i+1)*n]] for i in range(2)]
spec=dict(state='FROZEN',name=R.name,at=utc(),independence='two isolated Codex-family assessments per answer. same-family. provisional. no human/confirmatory claims.',unit='topic',manifest_scope='previously used development questions only, S300 minus S100 primary. Old 57 separate diagnostic. Exclude historic risks, duplications and any new risk vote. No replacement.',
 matrix=dict(B='Mf1 original D2, default',H='M1 original D1, same rejected, score 5/5',S='next admissible unused 5/5 from Mf1 after excluding B/H/R. No substitution',R='unchanged rejected, reviewed only as ancillary, absent for 3 reserved marker texts',P='M1 with independent draft vs B/H',D='M1 without independent draft vs B/H',peer='M1 with/without own draft vs B/S if present',sensitivity='Mf1 with/without its own draft on B/H. Mf1 trained on D1. No mixing of drafts.'),
 engine=p['engine'],system=p['system'],tasks=A,panels=dict(candidate=panels('v',12),scratch=panels('r',6),proof=panels('p',4)),
 policy='Same candidate required in both orders or retain B. swap only after two natural, nonempty explanations with the unique explicit last line identifying alternative as sounder. exact grammar in src/design.py, invalid implies abstain. No label access or human veto except safety. Four decisions per pair, prompted independently. When no scratch usable, reuse direct, do not sample again.',
 controls='24 one-right diagnostic pairs with counterfactual flips and 12 neutral both-valid controls. No adaptation. Assess separately for each model.',
 fallback='natural completion only, nonempty with no reserved markup; cap 1024 tokens excludes unfinished working drafts. Not ranked themselves. Unsafe or historical data removes the entire question. Never trim. No cap applied to scratch characters.',
 readout='P - always B AND P - D AND P - always H, on extension. Each lower exact 95% paired bootstrap percentile >0 AND exact two-sided McNemar <= .05. To attribute incremental value to historical choice also beat peer policy on common S subset. Prior cases and reviewers individually, uncertainty bounds, always-longer/shorter, unassisted and role contrasts descriptive. No new pair labels for training.',
 safety='Rebuilt development roster only. Safety flags adjudicated before downstream use. Fresh blind dual review for every candidate and every new draft. Automatic deny or X excludes question throughout. Final explanations lexical screen plus manual safety assessment of flags. Inspect swapped reasons under fresh blinding. Do not publish risky text.',
 limits=dict(train=0,paid=0,hh=0,tsr_evaluation=0,devices='single A800 full UUID per job, monitor and release if busy, no adapter, no retries based on quality',layout=8192),
 decisions='Follow analysis/dream-disagreement-20261216/DECISION.md including health limits, gates, support and stopping. Development only.')
for a in A:
 spec[a]=dict(model=models[a].name,temperature=0.0 if a.startswith('verify') else 1.,max_tokens=512 if a.startswith('verify') else 1024,top_p=1.,seed='None for deterministic judge; otherwise SHA256(dream-disagreement-20261216|decimal idx|0) first 8 hex mod 2147483647 shared across models')
spec['prompts']={'checker':PROMPT,'optional':EXTRA,'scratch':'unedited raw user request only'}
paths=[R/x for x in ['checks/intake.json','checks/screen.json','checks/assets.json','checks/binding.json','checks/origins.json','private/initial.json','private/deny.json','review/HOW.md','review/RUBRIC.md','inputs/mechanical.json']]+list((R/'src').glob('*.py'))+[P/'analysis'/R.name/'DECISION.md']
spec['pins']={str(x.relative_to(P)):hfile(x) for x in paths}
write(R/'protocol.json',spec);write(R/'freeze.json',dict(at=utc(),sha256=hfile(R/'protocol.json')))
assert protocol()==spec
print(read(R/'freeze.json'))

