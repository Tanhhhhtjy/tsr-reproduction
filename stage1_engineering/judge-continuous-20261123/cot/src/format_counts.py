"""Describe frozen native outputs after independent gate readback; no rescoring."""
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
def main():
    out={}
    metric=read(OUT/'checks/instrument.json')
    for kind in ('row','control'):
        formats=Counter();with_both=0;usable=0;reason_present=0;short_reason=0;cap=0;zero=0
        for key,r in metric['records'].items():
            if not key.startswith(kind+'-'):continue
            with_both+=all(r[k]['margin'] is not None for k in ('ab','ba'))
            for way in ('ab','ba'):
                p=OUT/'raw/instrument'/f'{key}-{way}.json';pin(p,r[way]['receipt'])
                d=read(p);s=d['output'].rstrip();lines=s.split('\n')
                legal=[j for j,line in enumerate(lines) if line in ('Answer: A','Answer: B')]
                if d['parsed_letter']:
                    cat='valid_verdict_with_reason' if d['reason_chars'] else 'valid_verdict_without_reason'
                    usable+=d['verdict'] is not None;reason_present+=bool(d['reason_chars'])
                    short_reason+=0<(d['reason_chars'] or 0)<=120
                elif s.strip() in ('A','B'):cat='only_bare_letter'
                elif len(legal)>1:cat='multiple_exact_verdict_lines'
                elif len(legal)==1:cat='exact_verdict_line_followed_by_text'
                else:cat='other_missing_exact_verdict'
                formats[cat]+=1;cap+=not d['eos'];zero+=not bool(s.strip())
        out[kind]=dict(directions=sum(formats.values()),categories=dict(formats),pairs_both_measurable=with_both,
            measurable_directions=usable,nonempty_reason_with_valid_verdict=reason_present,reason_within_120_and_valid=short_reason,
            cap_hit=cap,empty=zero)
    assert out['row']['directions']==40 and out['control']['directions']==8
    write(OUT/'checks/format-counts.json',dict(**out,gate_sha256=sha(OUT/'checks/instrument.json'),scoring_unchanged=True))
if __name__=='__main__':main()
