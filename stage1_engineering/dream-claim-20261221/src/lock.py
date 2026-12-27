"""One immutable preregistration before opening new logits."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main():
    assert not list((R/'raw').iterdir()) and not (R/'freeze.json').exists()
    assert read(R/'checks/preflight.json')['passed'] and read(R/'checks/binding.json')['stage']=='READY'
    code_and_inputs={str(p.relative_to(R)):hfile(p) for p in [*sorted((R/'src').glob('*.py')),*sorted((R/'inputs').glob('*.json')),
          *[R/'checks'/x for x in ('assets.json','binding.json','copy.json','preflight.json')]]}
    only={str(p.relative_to(P)):hfile(p) for p in [R/'private/metadata.json',E/'dream-peer-20261218/checks/feasibility.json',E/'dream-peer-20261218/checks/local-bound.json']}
    cfg=read(R/'inputs/design.json')
    p=dict(state='FROZEN',project=R.name,plan=hfile(D/'DECISION.md'),next=hfile(P/'analysis/dream-peer-20261218/NEXT.md'),
        model=str(M.relative_to(P)),fixture_key=hfile(R/'private/control-key.json'),code_and_inputs=code_and_inputs,analysis_only=only,engine='transformers 4.46.3 torch 2.5.1+cu124 bf16 sdpa',seed=42,
        n=dict(instrument=32,development=248),replicate='first two instrument directions only',batch=8,batching='left padding, order by prompt length then opaque ID. Separate test batch size two.',design=cfg,
        decision_readout='unconstrained unique maximum BF16 word logit at native assistant start; variants in design.codes. Refuse ties or any other token.',
        conditional_copy='Yes only; fixed colon opener, greedy among admissible continuations including closing quote, ties lower ID. One unique verbatim continuous nonempty word interval in precisely one of answer/request. At most 24 standalone and original tokens. Quotation exactness by construction.',
        direction_controls=dict(min_valid=30,min_true_negatives=1,min_defect_point_hits=1,expect=[16,16],all_required=True),
        development=dict(valid_min=236,require_both=True,action='swap only if first Y and alternate N; all other cases retain primary',direction_keys=['N=clear','Y=object','U=invalid'],
         benchmarks=['retain original','take shorter'],test='both strict positive and paired one-sided exact tail <=0.05; exact multinomial percentile bootstrap CI .025,.975',unit='question',near100=100,quality='original double votes only. No score joins on readout failure.',
         location='only old 43 focal answer tokens. Exact upper tails vs two independent-within-item random-start null calculations. Both <=.05 and positive. >=1 rescue and >=half these rescues must also hit. Do not infer validity from touching word.',
         background=['within the answer at the actual width, uniform over tokens','within the answer at the actual width, uniform over admissible copies'],cohort=[28,28,53,15]),
        exit=['STOP_INSTRUMENT','STOP_READOUT','STOP_SELECTION','STOP_LOCALIZATION','REVIEW_NEW_EVIDENCE_ONLY'],new_text='no unconstrained prose; only finite binary answer and existing approved quote',training=0,api=0,test_access=False,no_retries_after_scientific_result=True)
    write(R/'protocol.json',p);sha=hfile(R/'protocol.json')
    write(R/'freeze.json',dict(sha256=sha,at=utc(),no_data_output=True))
    assert protocol()==p
    print('FROZEN',sha)
    progress('READY',protocol=sha,gpu_seconds=0,estimate='one A800 120-300 seconds, 32+2 control first, at most 248 further directions')
if __name__=='__main__':main()
