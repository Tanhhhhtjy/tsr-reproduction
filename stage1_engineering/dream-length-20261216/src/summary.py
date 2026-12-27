from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[1]
def g(n):return json.loads((R/'checks'/(n+'.json')).read_bytes())
def h(x):return hashlib.sha256(x.read_bytes()).hexdigest()
def go():
 v=g('verification'); assert v['passed']and v['observed_end']['pairs']==139 and v['training']['matched_pairs']==3965
 p=g('training')['groups'];b=g('new');e=g('robust');q=g('quality')
 s=dict(study='dream-length-20261216',mode='posthoc_archived_only',chain='tsr-stage1-a800-rebuild-20261119T095410Z',arms=['M1','Mf1'],old_decision='NO_DEMONSTRATED_GAIN_REVIEW_LABELS',old_decision_unchanged=True,
        training_list=p['all'],selected_source={k:p[k]['contribution']for k in ['past','current']},sensitivity_train=e['train'],ties=g('capacity')['all'],
        eos_control=e['panels']['H'],eos_control_other_origin=e['panels']['B'],eos_selected=e['original'],quality=q,
        fresh=b['all'],lost=b['only_current'],verification=v,resources=dict(A800_hours=0,new_fits=0,new_model_outputs=0,external_calls=0,new_votes=0),
        limits=['fixed retained prompts and negative sources','139 old selected cases only for stop probability and quality','no quality grades on answers over the character limit','no intervention on training length'],
        checks={x.name:h(x)for x in sorted((R/'checks').glob('*.json'))})
 (R/'summary.json').write_text(json.dumps(s,allow_nan=False,sort_keys=True,indent=2)+'\n')
 print('passed',len(s['checks']),h(R/'summary.json'))
if __name__=='__main__':go()
