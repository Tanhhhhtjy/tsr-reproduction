"""Freeze training, comparison roles and statistical rules before accessing any quality labels."""
import sys,importlib.metadata
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
from gates import thresholds,TARGET
cpu();guard(False)
assert TARGET==thresholds()
u=read(pin(OLD/'protocol.json'));orig=read(pin(OLD/'freeze.json'))
a=read(K/'training-lock.json');v=read(K/'selection-verify.json');c=read(K/'cpu.json');l=read(K/'lengths.json');r=read(K/'reuse.json')
assert file(K/'training-lock.json')=='4a57dfe9309a87e8933742d266da23291a2b5aeb6d3b4284b9cb2d02bbbb7141'
assert v['witness']==a['selection']['witness']==WITNESS and a['selection']['mip_gap']==0.0
assert a['selection']['scipy']=='1.15.3' and a['landlock_abi']>=1 and len(a['blocked_sentinels'])==8
assert l['training']['5']['truncated']==0 and l['training']['5']['max_length']<=2560
assert all(not any(vv['cross'].values())for vv in l['evaluation']['overlap'].values())
assert c['all_pass'] and c['tests']==12 and not c['gpu_initialized'] and all(abs(z-math.log(2))<1e-4 for z in c['first_masks_equal_logp_fixture'].values())
assert 'IFEval OK 834 constraints' in (D/'logs/check.log').read_text()
assert sum(d['n']for d in r['checks'].values())==4800 and file(K/'assets.json')==r['models']['M1']
assert file(F/'eval.jsonl')==orig['files']['inputs/eval.jsonl']
assert all(file(D/k)==h for k,h in a['training'].items())
assert file(F/'schedule-5.json')==orig['files']['inputs/schedule-2.json']
for k in ('dpo.py','scoring.py','strict.py','recount.py'):assert file(HERE/k)==orig['files']['src/'+k]
fit={**u['fit'],'steps_all':86,'steps_per_seed':[43],'reference':'M1 frozen, no adapter','tail_pairs':2,'warmup_steps':5}
blind={**u['blind'],'pairs':MATCHES,'ordered_max':7344}
inference={**u['inference'],'models':MODELS,'outputs':3200,'panels':l['evaluation']}
stats={**u['statistics'],'bootstrap':{**u['statistics']['bootstrap'],'lower95':'linear 5th percentile of each paired statistic'},'GSM_transitions':'same extraction branches and last paragraph categories on identical IDs vs M1 and same-seed A2; human audit not a machine gate','interpretation':'comparison of joint selection changes under matched count/steps; different selected question sets, no causal attribution to one filter'}
protocol=dict(state='FROZEN',task=D.name,project='TSR exp/judge-tjy',start='20261231',instructions_sha256=file(pin(SPEC)),training_lock=file(K/'training-lock.json'),
 sources=dict(M1=str(LM),stage=read(K/'assets.json')['step'],assets=file(K/'assets.json'),raw_blind=read(K/'projection.json')['sources'],old=OLD_PROTOCOL,old_freeze=OLD_FREEZE,evidence_index=ARCHIVE_PIN,reuse=file(K/'reuse.json'),controls=CONTROL,models=r['models'],old_judges=r['judges']),
 arms={'5':dict(name='M2-Clean',models=MODELS,n=338,unit_weight=True,qa=[174,164],schedule_sha256=v['same_schedule_bytes_as_A2'])},
 selection=dict(reads='project M1 pool only, guarded Linux Landlock solve in a separate interpreter, denied external labels and prior results',directions='Observed non-lo tournament edges only, ab*ba<0, sign((ab-ba)/2), abs>=0.30, nonempty, legal deduplicated, different',unicode_caps=[2100,2500],absolute_gap=[1,250],bins_short_long=[[34,34]]*4+[[33,33]],mean_gap_chars=[-20,0],mean_gap_answer_tokens=[-5,0],max_more_tokens=169,tail='no new nonexempt standalone last-block kind <=240 chars, blank-line separated, even fence parity; confidence, note, reminder, invite, summary; exact patterns and exceptions pinned in rule.py',rule=file(HERE/'rule.py'),solver='scipy 1.15.3 HiGHS binary MILP, at most one per UID',options=a['selection']['options'],objective='2000*champion+round(abs(d)*1000)/1000+1e-4*removes+1e-5*(N-j)/N, j zero-based SHA256(tsr/m2c/alloc/v1/+key) rank',witness=WITNESS,witness_rule='sha256(sorted key/positive_slot/negative_slot, LF per record), exact else STOP',quality_labels='post-freeze composition only, separate interpreter'),
 fit=fit,inference=inference,blind=blind,statistics=stats,exclusions=u['exclusions'],
 development=dict(reference='M1 only, sum two seeds, unrounded integers, no alternative exits',operator='all',thresholds=TARGET,denominators=[1836,1836,918,1082,1200,1200],at_most=['over'],at_least=['J-Raw','J-PairCal','ifeval','parsed','exact'],report_separately=['blank','truncated','identical','invalid','direct C5 versus matched A2'],pass_route='REVIEW_M3_PREPARATION_ONLY',fail_route='STOP_M2_CLEAN',partial='INCOMPLETE'),
 stages=['CPU projection, lock, tests and freeze','offline composition','socket approval and distinct execution binding required before any accelerator', 'two fits only','new generations','two independent judge passes','seal','independent CPU audits and integer decisions'],
 operational=dict(physical=[0,1],allowed_uuids=UIDS,max_leases=3,per_lease_limit_s=2100,requires_file=str(SOCKET),separate_transport_binding=True,before=u['operational']['before'],after=u['operational']['after'],failure=u['operational']['failure'],external_api_calls=0))
dump(D/'protocol.json',protocol)
files=hashes([*HERE.glob('*.py'),*HERE.glob('*.sh'),*F.glob('*'),*(K/(k+'.json')for k in ['projection','assets','cpu','training-lock','selection-verify','lengths','reuse']),*(D/'reference').glob('*.jsonl')])
ext={str(pin(p)):h for p,h in PINS.items()if p not in (RAW_META,SELECTION)and p.parent!=REFSRC and not p.is_relative_to(D)}
for k,h in orig['external'].items():
 if k.endswith(('.py','validator-lock.json')):
    assert file(k)==h;ext[k]=h
for k in ('inputs/slots-2.jsonl','inputs/schedule-2.json','inputs/system.json','inputs/eval.jsonl'):
    assert file(OLD/k)==orig['files'][k];ext[str(OLD/k)]=orig['files'][k]
for actor in CONTROL:
    k=f'results/gen/{actor}.jsonl'
    assert file(OLD/k)==r['files'][k];ext[str(OLD/k)]=r['files'][k]
assert not any('b42-labels'in k for k in ext)
fp=D/'freeze.json'
freeze=dict(schema='m2-clean scientific freeze v1',frozen_at=read(fp)['frozen_at']if fp.exists()else now(),protocol_sha256=file(D/'protocol.json'),files=files,external=ext,external_api_calls=0,gpu_used=False,python=sys.version,versions={k:importlib.metadata.version(k)for k in ('numpy','scipy','transformers','peft','tokenizers','torch')})
dump(fp,freeze);print('protocol',file(D/'protocol.json'),'freeze',file(fp),'files',len(files),len(ext))
