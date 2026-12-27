"""Whole-study receipt and read-only reconciliation; primary counts are never overwritten."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from prepare import R,get,pin,put
O=R/'options'
s=get(R/'summary.json');v=get(R/'checks/recomputed.json');w=get(O/'checks/recomputed.json');o=get(O/'results.json')
assert v['verified'] and w['passed'] and v['summary']==pin(R/'summary.json') and w['summary']==pin(O/'results.json')
tab=collections.Counter(z['pair'] for i,z in get(R/'rows.json').items() if not z['risk'] and i not in o['withdrawn'])
assert tab==o['option_level_safety_sensitivity'] and tab['NN']==o['kept']
g=tab['NY'];l=tab['YN'];b=tab['YY'];complete=g+l+b+tab['NN']
gross=g+l+b
stats=dict(both_sides_resolved=complete,d1_only_pass=gross-g,d2_only_pass=gross-l,either_selected_pass=gross,extra_over_two=o['any_good'],observed_positive_coverage=gross+o['any_good'],unresolved_in_initial=sum(tab.values())-complete,new_safety_vetoes=o['withdrawn'])
assert len(o['withdrawn'])+complete==s['main']['complete']
meta=dict(summary=pin(R/'summary.json'),supplement=pin(O/'results.json'),primary_rows=pin(R/'rows.json'),option_rows=pin(O/'rows.json'),course='archival developer check only; no strategy deployed',combined_coverage_on_initial_clear_after_all_vetoes=stats,stage='COMPLETE',reviews=6+12,votes=v['blind_slots']+w['judgments'],new_answers=0,gpu_seconds=0,training=0,external_api=0,review_independence='same-family',acceptance_status='provisional',protected_benchmarks_unsealed=False,code=pin(Path(__file__)))
assert meta['votes']==946
put(R/'campaign.json',meta);print(meta)

