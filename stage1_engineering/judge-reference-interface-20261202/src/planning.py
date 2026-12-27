"""Score-blind timing envelope from old lease walls; no new forward."""
import sys,statistics as st
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from renderer import normalize
def main():
    sources=read(EV/'sources.json');gt=read(EV/'truth.json')
    qmap={r['id']:r['question'] for r in read(EV/'questions.json')}
    reps={s['source'] for s in sources if s['repeat']}
    new=read(EV/'new-open.json')
    all_ref=[];all_layout=[];logical_score=0
    for repeat in [False,True]:
        refset=set();grades=set()
        for t in gt:
            if repeat and t['source'] not in reps:continue
            q=qmap[t['id']]
            for nn in (False,True):
                qr=normalize(q) if nn else q;refset.add(qr)
                for j in (0,1):
                    # Distinct input questions also have distinct answer text pairs.
                    grades.add((qr,j,False));grades.add((qr,j,True))
                    logical_score+=2
        refset.update(r['question'] for r in (new[:1] if repeat else new))
        all_ref.append(len(refset));all_layout.append(len(grades))
    calraw=CAL/'formal/raw/public/unique'
    measures={}
    for m in ['base','Cal']:
        closed=[read(f) for f in (MECH/'interventions/raw'/m).glob('P*D*.json')]
        working=[read(f) for f in (MECH/'interventions/supplement/raw'/m).glob('G3Q*.json')]
        opens=([read(f) for f in calraw.glob('hs2-*_*/receipt.json')] if m=='Cal' else [])
        duration=lambda x:x['ended']-x['started']
        measures[m]=dict(closed_score_n=len(closed),closed_score_mean_s=st.mean(map(duration,closed)),
             ref_n=len(working),short_working_mean_tokens=st.mean(len(r['ids']) for r in working),
             ref_mean_s=st.mean(map(duration,working)),ref_wall_per_out_token=sum(map(duration,working))/sum(len(r['ids']) for r in working),
             public_n=len(opens),public_mean_s=st.mean(r['seconds'] for r in opens) if opens else None)
    setup=360;reserve=60
    def estimate(maxref,expensive_open):
        curr=setup+reserve
        for m,x in measures.items():
            ref=(128*x['ref_wall_per_out_token'] if maxref else x['ref_mean_s'])
            curr+=sum(all_layout)*x['closed_score_mean_s']+sum(all_ref)*ref
        x=measures['Cal']
        # No historical inputs cached in the budget assumptions for later stages.
        # Open/HS2 128-token sensitivity and expected mix (some objective) reported separately.
        refsteps=128 if expensive_open else 18
        curr+=(291+16)*refsteps*x['ref_wall_per_out_token']+694*x['public_mean_s']
        return curr
    put(EV/'budget.json',dict(logical_scores_new_per_model=logical_score,physical_new_reference_per_model=all_ref,physical_new_grade_plan_per_model=all_layout,
       reference_bounds='[unique, fresh repeats]; 12 independent open controls, 1 repeat. Bound for grade uses all valid objective references. OPEN alias or invalid ref lowers physical charge; a changed raw/normalized question is never assumed equivalent without exact vector equality.',
       empirical_seconds=measures,load_allowance_s=setup,hard_reserve_s=reserve,all_stages_typical_s=estimate(False,False),
       all_stages_all_references_at_128_s=estimate(True,True),max_seconds=7200,wall_assumptions='Whole historical request walls including IO. NEW reference uses prior harder remainder/gcd scratchpad average; typical public/pool uses an assumed average 18 decoded steps with original objective mix unknown. No current GPU witness. Elapsed stage/lease controller overrides this forecast.'))
if __name__=='__main__':main()
