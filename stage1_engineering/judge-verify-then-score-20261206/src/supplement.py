"""Report the pre-unblinding addendum separately, using only existing tokens and logits."""
from pathlib import Path
import sys
from collections import defaultdict,Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from summarize import distribution,call
def main():
    s=read(P/'summary.json');rs=read(P/'readouts.json');views=read(P/'per-view.json')
    closed=[r for r in views if r['group']=='closed']
    h=s['health']['closed'];p=s['by']['family'];flags=defaultdict(list);slices=defaultdict(Counter)
    for row in closed:
        keys=row['keys'];two=[rs[k] for k in keys]
        w=row['winner_slot'];ls=[x['last_line_u'] for x in two]
        flags[row['source']].append((all(x['u'] is not None for x in two),row['correct'],call(ls,w)))
        for i,x in enumerate(two):
            for dim,group in [('family',row['family']),('style',row['style']),('truth','true' if w==i else 'false')]:
                c=slices[dim,group];c['n']+=1;c['cap']+=x['stop']=='CAP';c['missing']+=x['u'] is None;c['cap_and_missing']+=x['u'] is None and x['stop']=='CAP'
    dirvals=[v for v in rs.values() if v['group']=='closed'];usable=h['format_valid']>=730 and h['Z_valid']['min']>=.5 and h['Z_valid']['mean']>=.9
    math_n=sum(p[f]['sources']['probe'] for f in ['sheets','halfstock']);rules=s['by']['label_type']['discrete']['sources']['probe']
    anc=sum(r['correct'] for r in s['mechanical']);pre=read(P/'provenance/brief-history.json')
    gate='INSTRUMENT_INSUFFICIENT' if not usable else 'ALL_COMPONENTS' if s['overall']['sources']['probe']>=96 and math_n>=28 and rules>=44 and anc==4 else 'PARTIAL_COMPONENTS' if s['overall']['sources']['probe']>=96 else 'BELOW_TOTAL'
    src_n=sum(all(r[0] for r in rows) for rows in flags.values());src_ok=sum(all(r[0] and r[1] for r in rows) for rows in flags.values())
    last_n=sum(v['last_line_u'] is not None for v in dirvals);last_both=sum(all(r[2] for r in rows) for rows in flags.values());last_views=sum(r[2] for rows in flags.values() for r in rows)
    b=sum(v['terminal_line'] and v['check_before_first'] for v in dirvals)
    miss=Counter(v['stop'] for v in dirvals if v['u'] is None)
    by={d:{k:v for (dim,k),v in slices.items() if dim==d} for d in ('family','style','truth')}
    out=dict(brief_history=pre,rule=gate,readout_health=usable,multidigit_correct=math_n,multidigit_n=64,discrete_correct=rules,discrete_n=96,anchors_correct=anc,valid_all_sources=src_n,correct_on_valid_sources=src_ok,reaches_exact_final_score=last_n,first_score_at_end=sum(v['terminal_line'] for v in dirvals),nonempty_check_and_first_score_at_end=b,valid_after_nonempty_text=sum(v['check_before_first'] for v in dirvals),positions_before_first=h['valid_score_index'],tokens_after_first_digit=distribution([v['tokens_after_first_digit'] for v in dirvals]),missing_by_stop=miss,cap_and_missing_by=by,last_line_counts={'source':last_both,'view':last_views,'format_valid':last_n},distinct_endpoints=sum(v['last_line_at']!=v['mark'] and v['mark'] is not None and v['last_line_at'] is not None for v in dirvals))
    write(P/'supplement.json',out)
    print(gate,last_both,math_n,rules,anc)
if __name__=='__main__':main()
